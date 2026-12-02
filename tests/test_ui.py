"""Workbench: auth, uploads, preflight, API run, Stop, self run with pasted reply, credential-free report."""
import json
import threading
import time
import urllib.error
import urllib.request

import pytest
from fakeserver import FakeServer, text_reply, tool_reply

from agentspell.ui import serve


@pytest.fixture
def wb(tmp_path):
    holder, ready = {}, threading.Event()
    t = threading.Thread(target=serve, kwargs=dict(port=0, workdir=tmp_path / "ui", ready=ready, holder=holder),
                         daemon=True)
    t.start()
    ready.wait(5)
    base = holder["url"].split("/?")[0]
    tok = holder["wb"].token

    def call(path, body=None, token=tok, host=None):
        req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                                     headers={"X-AgentSpell-Token": token, "Content-Type": "application/json",
                                              **({"Host": host} if host else {})})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read() or b"null") if "json" in r.headers.get("Content-Type", "") else r.read()
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                return e.code, json.loads(raw)
            except ValueError:
                return e.code, raw

    yield call, holder
    holder["httpd"].shutdown()


def wait_done(call, key, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        _, v = call(f"/api/run/{key}")
        if v["status"] not in ("running", "waiting"):
            return v
        time.sleep(0.1)
    raise AssertionError("run did not finish")


def test_auth_and_host_checks(wb):
    call, holder = wb
    assert call("/api/state", token="wrong")[0] == 403
    assert call("/api/state", host="evil.example:80")[0] == 403
    code, page = call("/")
    assert code == 200 and b"agentSpell workbench" in page


def test_upload_preflight_and_api_run(wb):
    call, holder = wb
    assert call("/api/upload", {"kind": "evidence", "name": "Paper (1).txt",
                                "text": "PHF6 mutations were detected in 3% of carriers."})[0] == 200
    code, err = call("/api/upload", {"kind": "evidence", "name": "x.txt", "text": "%PDF-1.4"})
    assert code == 400 and "convert PDFs" in err["error"]["message"]
    code, sk = call("/api/upload", {"kind": "skill", "name": "SKILL.md",
                                    "text": "---\nname: be-brief\ndescription: Short.\n---\nKeep it short.\n"})
    assert code == 200 and sk["id"] == "up:be-brief"
    _, st = call("/api/state")
    assert {a["id"] for a in st["agents"]} >= {"pkg:generic", "pkg:reviewer"}
    with FakeServer([tool_reply([("c1", "read_excerpt", {"source": "Paper (1).txt", "query": "3%"})]),
                     text_reply("PHF6 in 3%.")]) as srv:
        cfg = {"route": "modelspell", "agent": "pkg:reviewer", "skills": ["up:be-brief", "pkg:quote-evidence"],
               "evidence": [{"id": "Paper (1).txt", "inline": False}], "task": "Discuss PHF6", "tools": ["read_excerpt"],
               "model": {"endpoint": "openai_compat", "base_url": srv.url, "model": "fake", "max_tokens": 100}}
        code, pf = call("/api/preflight", cfg)
        assert code == 200 and [s["name"] for s in pf["skills"]] == ["be-brief", "quote-evidence"]
        assert "Selected procedure 2: quote-evidence" in pf["instructions"]
        call("/api/session-key", {"endpoint": "openai_compat", "key": "sk-secretvalue1234567890abcd"})
        _, r = call("/api/run", cfg)
        v = wait_done(call, r["key"])
    assert v["status"] == "succeeded" and v["result"]["text"] == "PHF6 in 3%."
    assert v["result"]["outputs"][0]["meta"]["matches"] == 1
    assert [s["name"] for s in v["result"]["skills"]] == ["be-brief", "quote-evidence"]
    code, rep = call(f"/api/report/{r['key']}")
    blob = json.dumps(rep)
    assert code == 200 and "sk-secretvalue" not in blob and rep["result"]["agent"]["id"] == "reviewer"
    assert "quote_audit" in rep


def test_edited_agent_is_recorded(wb):
    call, _ = wb
    _, st = call("/api/state")
    text = next(a for a in st["agents"] if a["id"] == "pkg:generic")["text"].replace("Generic worker", "Edited worker")
    with FakeServer([text_reply("ok")]) as srv:
        _, r = call("/api/run", {"route": "modelspell", "agent": "pkg:generic", "agent_text": text, "task": "t",
                                 "model": {"endpoint": "openai_compat", "base_url": srv.url, "model": "m"}})
        v = wait_done(call, r["key"])
        assert "Edited worker" in srv.requests[0]["messages"][0]["content"]
    assert v["result"]["agent"]["source"].endswith("(edited in workbench)")


def test_preflight_errors_are_shown(wb):
    call, _ = wb
    code, e = call("/api/upload", {"kind": "skill", "name": "s.md",
                                   "text": "---\nname: needs\ndescription: d\nmetadata:\n  agentspell.required_capabilities: '[\"read_excerpt\"]'\n---\nx\n"})
    code, e = call("/api/preflight", {"route": "self", "agent": "pkg:generic", "skills": ["up:needs"], "task": "t"})
    assert code == 400 and "requires 'read_excerpt'" in e["error"]["message"]


def test_stop_api_run(wb):
    call, _ = wb
    with FakeServer([text_reply("late")]) as srv:
        srv.block = threading.Event()
        _, r = call("/api/run", {"route": "modelspell", "agent": "pkg:generic", "task": "t",
                                 "model": {"endpoint": "openai_compat", "base_url": srv.url, "model": "m"}})
        time.sleep(0.3)
        call("/api/stop", {"key": r["key"]})
        v = wait_done(call, r["key"])
    assert v["status"] == "cancelled"


def test_self_run_pending_turn_and_pasted_reply(wb):
    call, _ = wb
    call("/api/upload", {"kind": "evidence", "name": "n.txt", "text": "PHF6 note."})
    _, r = call("/api/run", {"route": "self", "agent": "pkg:reviewer", "task": "t", "tools": ["read_excerpt"],
                             "evidence": [{"id": "n.txt"}], "local_only": True, "host": "pytest host"})
    _, v = call(f"/api/run/{r['key']}")
    assert v["status"] == "waiting" and v["self"]["pending_turn"] == "t1"
    reply = json.dumps({**v["self"]["reply_examples"]["final"], "text": "done"})
    code, out = call("/api/advance", {"key": r["key"], "reply": reply})
    assert code == 200 and out["status"] == "succeeded"
    _, v = call(f"/api/run/{r['key']}")
    assert v["result"]["run"]["route_info"]["locality"] == "keep within this host"
    assert v["result"]["run"]["route_info"]["host"] == "pytest host"
