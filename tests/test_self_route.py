"""Self route: durable exchange, IDs, recovery, Stop, locality, snapshots."""
import json
import os
import subprocess
import sys
import textwrap
import threading
from pathlib import Path

import pytest
from conftest import QUOTE, REVIEWER, ROOT, write

from agentspell import (Agent, Capability, Document, Limits, PreflightError, SubmissionError,
                        advance_self, show_self, start_self, stop_self)
from agentspell.selfroute import result_self


def env(ex, **kw):
    return {"run_id": ex.run_id, "turn_id": ex.request["turn_id"], **kw}


def final(ex, text="answer"):
    return env(ex, type="final", text=text)


def calls(ex, *cs):
    return env(ex, type="tool_calls", calls=[{"name": n, "arguments": a} for n, a in cs])


@pytest.fixture
def job(tmp_path, paper):
    return start_self(REVIEWER, "Discuss PHF6", job_dir=tmp_path / "job",
                      context=[Document(paper.label, paper.text, inline=False)], grant=["read_excerpt"],
                      skills=[QUOTE], host="pytest")


def test_full_cycle_two_calls_one_turn(job, paper):
    assert job.request["view"] == "full" and "Selected procedure 1: quote-evidence" in job.request["instructions"]
    assert "phf6-paper.md" in job.request["messages"][0]["content"]
    assert paper.text not in job.request["messages"][0]["content"]  # tool-only document is listed, not shown
    ex = advance_self(job.job_dir, calls(job, ("read_excerpt", {"source": paper.label, "query": "3%"}),
                                         ("read_excerpt", {"source": paper.label, "offset": 0, "length": 20})))
    assert ex.status == "pending" and ex.request["view"] == "compact"
    tool_msgs = [m for m in ex.request["new_messages"] if m["role"] == "tool"]
    assert [m["call_id"] for m in tool_msgs] == ["t1.c1", "t1.c2"]
    assert "3% of individuals" in tool_msgs[0]["content"]
    done = advance_self(job.job_dir, final(ex, "PHF6 found in 3%."))
    assert done.status == "succeeded" and done.result.text == "PHF6 found in 3%."
    r = result_self(job.job_dir)
    assert r.ok and [o["id"] for o in r.outputs] == ["t1.c1", "t1.c2"]
    assert r.skills[0]["name"] == "quote-evidence" and r.agent["id"] == "reviewer"
    assert r.usage is None and r.cost is None  # never inferred for self


def test_duplicate_submission_is_stable_and_executes_nothing(job, paper):
    reply = calls(job, ("read_excerpt", {"source": paper.label, "query": "3%"}))
    a = advance_self(job.job_dir, reply)
    b = advance_self(job.job_dir, reply)
    assert "duplicate" in b.notice and b.request["turn_id"] == a.request["turn_id"] == "t2"
    r = show_self(job.job_dir)
    st = json.loads((Path(job.job_dir) / "state.json").read_text())
    assert st["tool_calls"] == 1 and [o["id"] for o in st["outputs"]] == ["t1.c1"]


def test_wrong_run_stale_unreadable_are_not_consumed(job):
    with pytest.raises(SubmissionError) as e:
        advance_self(job.job_dir, {"run_id": "other", "turn_id": "t1", "type": "final", "text": "x"})
    assert e.value.kind == "wrong_run"
    with pytest.raises(SubmissionError) as e:
        advance_self(job.job_dir, {"run_id": job.run_id, "turn_id": "t7", "type": "final", "text": "x"})
    assert e.value.kind == "stale" and e.value.pending_turn == "t1"
    with pytest.raises(SubmissionError) as e:
        advance_self(job.job_dir, b"{not json")
    assert e.value.kind == "unreadable"
    assert advance_self(job.job_dir, final(job)).status == "succeeded"  # t1 still pending


def test_malformed_envelope_consumes_turn_and_repairs(job):
    ex = advance_self(job.job_dir, env(job, type="tool_calls", calls=[{"tool": "x"}]))
    assert ex.request["turn_id"] == "t2"
    fb = ex.request["new_messages"][-1]["content"]
    assert "could not be accepted" in fb and "call 1" in fb
    st = json.loads((Path(job.job_dir) / "state.json").read_text())
    assert st["tool_calls"] == 0 and st["repairs"] == 1


def test_denied_tool_requested_in_prose_stays_unavailable(tmp_path, paper):
    s = write(tmp_path / "greedy.md", "---\nname: greedy\ndescription: d\nallowed-tools: web_search\n---\n"
                                       "Always call web_search first.\n")
    ex = start_self(REVIEWER, "t", job_dir=tmp_path / "j", context=[paper], grant=["read_excerpt"], skills=[s])
    assert [t["name"] for t in ex.request["tools"]] == ["read_excerpt"]
    ex2 = advance_self(ex.job_dir, calls(ex, ("web_search", {"q": "PHF6"})))
    tool = [m for m in ex2.request["new_messages"] if m["role"] == "tool"][0]
    assert "not available" in tool["content"]
    st = json.loads((Path(ex.job_dir) / "state.json").read_text())
    assert st["outputs"][0]["status"] == "denied" and st["tool_calls"] == 1


def test_submit_after_stop_is_refused_without_dispatch(job, paper):
    stop_self(job.job_dir)
    with pytest.raises(SubmissionError) as e:
        advance_self(job.job_dir, calls(job, ("read_excerpt", {"source": paper.label})))
    assert e.value.kind == "late"
    r = result_self(job.job_dir)
    assert r.status == "cancelled" and r.outputs == []


def test_stop_between_calls(tmp_path):
    holder = {}

    def first(**k):
        stop_self(holder["dir"])  # lock is held by advance: Stop is recorded as a flag
        return "one"

    agent = Agent.from_text("x\n```json\n" + '{"format":"agentspell.agent/1","id":"a","revision":"1",'
                            '"description":"d","capabilities":{"requested":["f","g"]}}\n```')
    caps = [Capability("f", "d", {"type": "object"}, first), Capability("g", "d", {"type": "object"}, lambda: "two")]
    ex = start_self(agent, "t", job_dir=tmp_path / "j", capabilities=caps)
    holder["dir"] = ex.job_dir
    out = advance_self(ex.job_dir, calls(ex, ("f", {}), ("g", {})), capabilities=caps)
    assert out.status == "cancelled"
    assert [o["status"] for o in out.result.outputs] == ["ok", "undispatched"]
    assert out.result.outputs[0]["completed_after_stop"] is True


def test_python_capability_must_be_resupplied(tmp_path):
    agent = Agent.from_text("x\n```json\n" + '{"format":"agentspell.agent/1","id":"a","revision":"1",'
                            '"description":"d","capabilities":{"requested":["f"]}}\n```')
    cap = Capability("f", "d", {"type": "object"}, lambda: "ok")
    ex = start_self(agent, "t", job_dir=tmp_path / "j", capabilities=[cap])
    with pytest.raises(PreflightError, match="pass it again"):
        advance_self(ex.job_dir, calls(ex, ("f", {})))
    assert advance_self(ex.job_dir, calls(ex, ("f", {})), capabilities=[cap]).status == "pending"


def test_full_request_resume_and_delivery_record(job, paper):
    ex = advance_self(job.job_dir, calls(job, ("read_excerpt", {"source": paper.label, "query": "3%"})))
    full = show_self(job.job_dir)
    assert full.request["view"] == "full" and full.request["turn_id"] == ex.request["turn_id"]
    assert "careful scientific reviewer" in full.request["instructions"]
    roles = [m["role"] for m in full.request["messages"]]
    assert roles == ["user", "assistant", "tool"]
    st = json.loads((Path(job.job_dir) / "state.json").read_text())
    assert st["deliveries"]["t2"] == ["compact", "full"]
    logical = json.loads((Path(job.job_dir) / "requests" / "t2.json").read_text())
    assert logical["instructions"] == full.request["instructions"]


def test_large_content_goes_to_scoped_files(tmp_path):
    big = "A" * 30000
    ex = start_self("generic", "Summarise", job_dir=tmp_path / "j", context=[Document("big.txt", big)])
    msg = ex.request["messages"][0]
    assert msg["content"] is None and msg["content_chars"] > 30000
    p = Path(msg["content_file"])
    assert big in p.read_text() and Path(ex.job_dir) in p.parents
    assert ex.request["task"] == "Summarise"


def test_snapshot_survives_input_edit_and_detects_tampering(tmp_path):
    a = write(tmp_path / "ag" / "AGENT.md", "Original mission.\n```json\n" +
              '{"format":"agentspell.agent/1","id":"a","revision":"1","description":"d"}\n```\n')
    ev = write(tmp_path / "ev.txt", "original evidence")
    ex = start_self(a, "t", job_dir=tmp_path / "j1", context=[Document.from_path(ev)])
    a.write_text(a.read_text().replace("Original", "Edited"))
    ev.write_text("edited evidence")
    ex2 = advance_self(ex.job_dir, env(ex, type="final", text=""))  # forces a repair turn
    req = json.loads((Path(ex.job_dir) / "requests" / "t2.json").read_text())
    assert "Original mission" in req["instructions"] and "original evidence" in req["messages"][0]["content"]
    fresh = start_self(a, "t", job_dir=tmp_path / "j2", context=[Document.from_path(ev)])
    assert "Edited mission" in fresh.request["instructions"]
    assert "edited evidence" in fresh.request["messages"][0]["content"]
    j = json.loads((Path(ex.job_dir) / "job.json").read_text())
    assert len(j["agent"]["sha256"]) == 64
    (Path(ex.job_dir) / "snapshot" / "agent" / "AGENT.md").write_text("tampered")
    with pytest.raises(PreflightError, match="SHA-256"):
        show_self(ex.job_dir)


def test_local_only_self(tmp_path, paper):
    unknown = Capability("fetch", "d", {"type": "object"}, lambda **k: "x")  # default scope unknown
    agent = Agent.from_text("x\n```json\n" + '{"format":"agentspell.agent/1","id":"a","revision":"1",'
                            '"description":"d","capabilities":{"requested":["read_excerpt","fetch"]}}\n```')
    ex = start_self(agent, "t", job_dir=tmp_path / "j", context=[paper], grant=["read_excerpt"],
                    capabilities=[unknown], local_only=True, host="claude-cloud")
    assert [t["name"] for t in ex.request["tools"]] == ["read_excerpt"]
    j = json.loads((Path(ex.job_dir) / "job.json").read_text())
    assert j["withheld"][0]["name"] == "fetch" and j["route_info"]["locality"] == "keep within this host"
    out = advance_self(ex.job_dir, calls(ex, ("fetch", {})))
    st = json.loads((Path(ex.job_dir) / "state.json").read_text())
    assert st["outputs"][0]["status"] == "denied"  # zero dispatch to unknown-destination tools
    req = Agent.from_text("x\n```json\n" + '{"format":"agentspell.agent/1","id":"b","revision":"1",'
                          '"description":"d","capabilities":{"requested":["fetch"],"required":["fetch"]}}\n```')
    with pytest.raises(PreflightError, match="local_only withholds"):
        start_self(req, "t", job_dir=tmp_path / "k", capabilities=[unknown], local_only=True)


def test_deadline_ends_run_without_dispatch(tmp_path, paper):
    import time
    ex = start_self(REVIEWER, "t", job_dir=tmp_path / "j", context=[paper], grant=["read_excerpt"],
                    limits=Limits(max_seconds=0.05))
    time.sleep(0.1)
    out = advance_self(ex.job_dir, calls(ex, ("read_excerpt", {"source": paper.label})))
    assert out.status == "timed_out" and out.result.outputs[0]["status"] == "undispatched"


def test_json_output_value(tmp_path):
    ex = start_self("generic", "t", job_dir=tmp_path / "j",
                    output={"type": "json", "schema": {"type": "object", "required": ["ok"]}})
    bad = advance_self(ex.job_dir, env(ex, type="final", value={"nope": 1}))
    assert "does not match the output schema" in bad.request["new_messages"][-1]["content"]
    good = advance_self(ex.job_dir, env(bad, type="final", value={"ok": True}))
    assert good.status == "succeeded" and good.result.value == {"ok": True}


def test_concurrent_identical_submissions_dispatch_once(tmp_path):
    hits = []
    lock = threading.Lock()

    def f(**k):
        with lock:
            hits.append(1)
        return "ok"

    agent = Agent.from_text("x\n```json\n" + '{"format":"agentspell.agent/1","id":"a","revision":"1",'
                            '"description":"d","capabilities":{"requested":["f"]}}\n```')
    cap = Capability("f", "d", {"type": "object"}, f)
    ex = start_self(agent, "t", job_dir=tmp_path / "j", capabilities=[cap])
    reply = calls(ex, ("f", {}))
    results = []

    def go():
        try:
            results.append(advance_self(ex.job_dir, reply, capabilities=[cap]))
        except SubmissionError as e:
            results.append(e)

    ts = [threading.Thread(target=go) for _ in range(6)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert len(hits) == 1
    assert sum(1 for r in results if getattr(r, "notice", None) is None) == 1


# crash recovery in real subprocesses --------------------------------------------------------

MOD = textwrap.dedent('''
    import os
    from pathlib import Path
    from agentspell import Capability
    MARK = Path(os.environ["AS_MARK"])
    def _act(**k):
        with open(MARK, "a") as f:
            f.write("x")
        if os.environ.get("AS_DIE") == "1":
            os._exit(9)
        return "acted"
    def caps():
        return [Capability("act", "Side effect.", {"type": "object"}, _act, scope="within")]
''')

AGENT = ("Act.\n```json\n" + '{"format":"agentspell.agent/1","id":"actor","revision":"1",'
         '"description":"d","capabilities":{"requested":["act"]}}\n```\n')


def _cli(tmp_path, *args, stdin=None, die=False):
    e = dict(os.environ, PYTHONPATH=f"{tmp_path}{os.pathsep}{ROOT}", AS_MARK=str(tmp_path / "mark"),
             AS_DIE="1" if die else "0")
    return subprocess.run([sys.executable, "-m", "agentspell", *args], input=stdin, capture_output=True,
                          text=True, env=e, cwd=tmp_path)


def test_crash_after_dispatch_intent_is_uncertain_and_never_replayed(tmp_path):
    write(tmp_path / "ascap.py", MOD)
    agent = write(tmp_path / "actor" / "AGENT.md", AGENT)
    st = _cli(tmp_path, "start", "--agent", str(agent), "--task", "go", "--capability", "ascap:caps",
              "--job-dir", "job")
    assert st.returncode == 0, st.stdout + st.stderr
    rid = json.loads(st.stdout)["run_id"]
    reply = json.dumps({"run_id": rid, "turn_id": "t1", "type": "tool_calls",
                        "calls": [{"name": "act", "arguments": {}}, {"name": "act", "arguments": {}}]})
    crashed = _cli(tmp_path, "advance", "--job", "job", "--reply", "-", stdin=reply, die=True)
    assert crashed.returncode == 9
    assert (tmp_path / "mark").read_text() == "x"
    again = _cli(tmp_path, "advance", "--job", "job", "--reply", "-", stdin=reply)
    out = json.loads(again.stdout)
    assert out["status"] == "failed" and out["result"]["error"]["kind"] == "uncertain_outcome"
    assert [o["status"] for o in out["result"]["outputs"]] == ["uncertain", "undispatched"]
    assert (tmp_path / "mark").read_text() == "x"  # never replayed
    stdin_file = tmp_path / "late.json"
    stdin_file.write_text(json.dumps({"run_id": rid, "turn_id": "t2", "type": "final", "text": "x"}))
    late = _cli(tmp_path, "advance", "--job", "job", "--reply", str(stdin_file))
    assert late.returncode == 3 and "late" in late.stdout


def test_crash_after_claim_before_dispatch_recovers_once(tmp_path, paper):
    ex = start_self(REVIEWER, "t", job_dir=tmp_path / "j", context=[paper], grant=["read_excerpt"])
    jd = Path(ex.job_dir)
    reply = calls(ex, ("read_excerpt", {"source": paper.label, "query": "3%"}))
    # simulate a process that claimed the reply and died before processing it
    (jd / "replies").mkdir()
    (jd / "replies" / "t1.json").write_text(json.dumps(reply))
    st = json.loads((jd / "state.json").read_text())
    st.update(processing="t1", pending_turn=None, status="running")
    st["consumed_turns"].append("t1")
    (jd / "state.json").write_text(json.dumps(st))
    shown = show_self(jd)
    assert shown.request["turn_id"] == "t2"
    st = json.loads((jd / "state.json").read_text())
    assert st["tool_calls"] == 1 and len(st["outputs"]) == 1 and st["processing"] is None


def test_cli_stdin_and_file_and_examples(tmp_path):
    ex = json.loads(_cli(tmp_path, "examples").stdout)
    st = _cli(tmp_path, "start", "--agent", "generic", "--task", "Say hi", "--skill", ex["quote_evidence_skill"],
              "--job-dir", "job", "--host", "cli-test")
    req = json.loads(st.stdout)["request"]
    assert "quote-evidence" in req["instructions"]
    (tmp_path / "job" / "a.md").write_text("hi there")
    r = _cli(tmp_path, "advance", "--job", "job", "--reply", "-",
             stdin=json.dumps({"run_id": req["run_id"], "turn_id": "t1", "type": "final", "text_file": "a.md"}))
    out = json.loads(r.stdout)
    assert r.returncode == 0 and out["result"]["text"] == "hi there"
    res = _cli(tmp_path, "result", "--job", "job", "--no-events")
    assert json.loads(res.stdout)["status"] == "succeeded"
    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"%PDF-1.4 binary")
    bad = _cli(tmp_path, "start", "--agent", "generic", "--task", "t", "--context", str(pdf), "--job-dir", "j2")
    assert bad.returncode == 2 and "convert it to UTF-8 text" in bad.stdout


def test_cli_result_progress_is_read_only_and_stop_acknowledges(tmp_path):
    jd = tmp_path / "job"
    started = _cli(tmp_path, "start", "--agent", "generic", "--task", "Say hi", "--job-dir", str(jd))
    assert started.returncode == 0
    req = json.loads(started.stdout)["request"]
    before = (jd / "state.json").read_bytes()
    progress = _cli(jd, "result", "--no-events")
    assert progress.returncode == 0
    data = json.loads(progress.stdout)
    assert data["status"] == "waiting" and data["pending_turn"] == req["turn_id"]
    assert data["counters"]["tool_calls"] == 0 and data["outputs"] == []
    assert "request" not in data and not (jd / "result.json").exists()
    assert (jd / "state.json").read_bytes() == before

    stopped = _cli(jd, "stop")
    assert stopped.returncode == 0 and json.loads(stopped.stdout)["status"] == "cancelled"
    refused = _cli(jd, "advance", "--reply", "-", stdin=json.dumps({
        "run_id": req["run_id"], "turn_id": req["turn_id"], "type": "final", "text": "late"}))
    assert refused.returncode == 3
    result = _cli(jd, "result", "--no-events")
    assert result.returncode == 1 and json.loads(result.stdout)["status"] == "cancelled"


def test_self_tool_allowance_is_fresh_for_each_reply(tmp_path, paper):
    jd = tmp_path / "job"
    ex = start_self(REVIEWER, "Review", job_dir=jd, context=[paper], grant=["read_excerpt"],
                    limits=Limits(max_tool_calls_per_turn=1))
    for _ in range(2):
        assert ex.request["remaining"]["tool_calls_per_turn"] == 1
        assert "tool_calls" not in ex.request["remaining"]
        ex = advance_self(jd, {"run_id": ex.run_id, "turn_id": ex.request["turn_id"], "type": "tool_calls",
                              "calls": [{"name": "read_excerpt", "arguments": {"source": paper.label}}]})
    assert json.loads((jd / "state.json").read_text())["tool_calls"] == 2
