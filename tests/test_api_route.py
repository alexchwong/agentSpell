"""API route through modelSpell against a scripted openai_compat server."""
import threading

import pytest
from conftest import QUOTE, REVIEWER
from fakeserver import FakeServer, text_reply, tool_reply

from agentspell import (Agent, Capability, CapabilityError, Limits, PreflightError, StopHandle,
                        excerpt_reader, model, run)
from modelspell import Endpoint


def binding(url, **kw):
    return model(Endpoint("openai_compat", base_url=url), "fake", **kw)


def test_tool_turn_then_final(paper):
    with FakeServer([
        tool_reply([("c1", "read_excerpt", {"source": paper.label, "query": "3%"}),
                    ("c2", "read_excerpt", {"source": paper.label, "offset": 0, "length": 40})]),
        text_reply("PHF6 is found in 3% of CH. [phf6-paper.md]"),
    ]) as srv:
        r = run(Agent.load(REVIEWER), "Discuss PHF6 in CHIP", context=[paper], model=binding(srv.url),
                capabilities=[excerpt_reader([paper])], skills=[QUOTE])
    assert r.ok, r.error
    assert r.text.startswith("PHF6 is found")
    assert [o["id"] for o in r.outputs] == ["c1", "c2"]
    assert all(o["status"] == "ok" for o in r.outputs)
    assert "3% of individuals" in r.outputs[0]["content"]
    # continuation carries exactly one result per call ID, in order
    tool_msgs = [m for m in srv.requests[1]["messages"] if m["role"] == "tool"]
    assert [m["tool_call_id"] for m in tool_msgs] == ["c1", "c2"]
    # skill procedure and agent instructions are in the system prompt
    system = srv.requests[0]["messages"][0]["content"]
    assert "Selected procedure 1: quote-evidence" in system and "careful scientific reviewer" in system
    assert [t["function"]["name"] for t in srv.requests[0]["tools"]] == ["read_excerpt"]
    assert r.usage == {"input_tokens": 20, "output_tokens": 10, "total_tokens": 30}
    assert r.cost is None  # openai_compat reports no cost: never inferred as zero
    assert r.skills[0]["name"] == "quote-evidence" and r.agent["id"] == "reviewer"


def test_recoverable_error_then_correction(paper):
    with FakeServer([
        tool_reply([("c1", "read_excerpt", {"source": "nope.md"})]),
        tool_reply([("c2", "read_excerpt", {"source": paper.label, "bogus": 1})]),
        tool_reply([("c3", "web_search", {"q": "x"})]),
        tool_reply([("c4", "read_excerpt", "{not json")]),
        tool_reply([("c5", "read_excerpt", {"source": paper.label, "query": "small"})]),
        text_reply("done"),
    ]) as srv:
        r = run(Agent.load(REVIEWER), "t", context=[paper], model=binding(srv.url),
                capabilities=[excerpt_reader([paper])])
    assert r.ok
    st = [o["status"] for o in r.outputs]
    assert st == ["error", "invalid_arguments", "denied", "invalid_arguments", "ok"]
    assert "unknown source" in r.outputs[0]["content"]
    assert r.counters["tool_calls"] == 5  # denials and bad arguments are charged


def test_oversized_batch_dispatches_nothing(paper):
    hits = []
    cap = Capability("read_excerpt", "d", {"type": "object"}, lambda **k: hits.append(k) or "x", scope="within")
    calls = [(f"c{i}", "read_excerpt", {}) for i in range(21)]
    with FakeServer([tool_reply(calls)]) as srv:
        r = run(Agent.load(REVIEWER), "t", model=binding(srv.url), capabilities=[cap])
    assert r.status == "limit_exhausted" and hits == []
    assert r.error["kind"] == "max_tool_calls_per_turn"
    assert {o["status"] for o in r.outputs} == {"undispatched"}
    assert len(srv.requests) == 1  # no wrap-up model call


def test_full_tool_batch_allowed_each_turn_without_spending_extra_model_turns():
    cap = Capability("read_excerpt", "d", {"type": "object"}, lambda: "x", scope="within")
    script = [tool_reply([(f"c{t}-{i}", "read_excerpt", {}) for i in range(20)]) for t in range(11)]
    with FakeServer([*script, text_reply("done")]) as srv:
        r = run(Agent.load(REVIEWER), "t", model=binding(srv.url), capabilities=[cap])
    assert r.ok and r.counters["turns"] == len(srv.requests) == 12
    assert r.counters["tool_calls"] == len(r.outputs) == 220
    assert all(o["status"] == "ok" for o in r.outputs)


def test_capability_error_vs_unexpected_exception(paper):
    def known(**k):
        raise CapabilityError("lookup refused, nothing sent")

    def boom(**k):
        raise RuntimeError("socket closed after write sk-or-v1-0123456789abcdef0123")

    agent = Agent.from_text("Do it.\n```json\n" + '{"format":"agentspell.agent/1","id":"a","revision":"1",'
                            '"description":"d","capabilities":{"requested":["k","b","k2"]}}\n```')
    caps = [Capability("k", "d", {"type": "object"}, known), Capability("b", "d", {"type": "object"}, boom),
            Capability("k2", "d", {"type": "object"}, lambda: "never")]
    with FakeServer([tool_reply([("c1", "k", {}), ("c2", "b", {}), ("c3", "k2", {})])]) as srv:
        r = run(agent, "t", model=binding(srv.url), capabilities=caps)
    assert [o["status"] for o in r.outputs] == ["error", "uncertain", "undispatched"]
    assert r.status == "failed" and r.error["kind"] == "uncertain_outcome" and r.error["call_id"] == "c2"
    assert "sk-or-v1-0123" not in str(r.to_dict())
    assert len(srv.requests) == 1


def test_truncated_tool_turn_dispatches_nothing_and_repairs(paper):
    hits = []
    cap = Capability("read_excerpt", "d", {"type": "object"}, lambda **k: hits.append(1) or "x")
    with FakeServer([tool_reply([("c1", "read_excerpt", {})], finish="length"), text_reply("ok")]) as srv:
        r = run(Agent.load(REVIEWER), "t", model=binding(srv.url), capabilities=[cap])
    assert r.ok and hits == [] and r.counters["repairs"] == 1
    assert "did not finish cleanly" in srv.requests[1]["messages"][-1]["content"]


def test_turn_limit_returns_partial_without_extra_call(paper):
    with FakeServer([tool_reply([("c1", "read_excerpt", {"source": paper.label})], text="Thinking so far")]) as srv:
        r = run(Agent.load(REVIEWER), "t", context=[paper], model=binding(srv.url),
                capabilities=[excerpt_reader([paper])], limits=Limits(max_turns=1))
    assert r.status == "limit_exhausted" and r.partial and r.text == "Thinking so far"
    assert r.outputs[0]["status"] == "ok" and len(srv.requests) == 1


def test_stop_between_calls(paper):
    stop = StopHandle()

    def first(**k):
        stop.stop()
        return "one"

    agent = Agent.from_text("x\n```json\n" + '{"format":"agentspell.agent/1","id":"a","revision":"1",'
                            '"description":"d","capabilities":{"requested":["f","g"]}}\n```')
    caps = [Capability("f", "d", {"type": "object"}, first), Capability("g", "d", {"type": "object"}, lambda: "two")]
    with FakeServer([tool_reply([("c1", "f", {}), ("c2", "g", {})])]) as srv:
        r = run(agent, "t", model=binding(srv.url), capabilities=caps, stop=stop)
    assert r.status == "cancelled"
    assert [o["status"] for o in r.outputs] == ["ok", "undispatched"]
    assert r.outputs[0].get("completed_after_stop") is True


def test_stop_cancels_active_api_call(paper):
    stop = StopHandle()
    with FakeServer([text_reply("late")]) as srv:
        srv.block = threading.Event()
        threading.Timer(0.3, stop.stop).start()
        r = run(Agent.generic(), "t", model=binding(srv.url), stop=stop)
    assert r.status == "cancelled" and r.error["kind"] == "stopped"


def test_truncation_marker(paper):
    big = "x" * 50
    cap = Capability("read_excerpt", "d", {"type": "object"}, lambda **k: big)
    with FakeServer([tool_reply([("c1", "read_excerpt", {})]), text_reply("ok")]) as srv:
        r = run(Agent.load(REVIEWER), "t", model=binding(srv.url), capabilities=[cap],
                limits=Limits(max_tool_result_chars=10))
    o = r.outputs[0]
    assert o["truncated"] and o["original_chars"] == 50 and o["delivered_chars"] == 10
    assert "truncated from 50 to 10" in o["content"]


def test_json_output_contract_repair():
    out = {"type": "json", "schema": {"type": "object", "properties": {"n": {"type": "integer"}},
                                      "required": ["n"], "additionalProperties": False}}
    with FakeServer([text_reply("not json"), text_reply('{"n": "x"}'), text_reply('{"n": 3}')]) as srv:
        r = run(Agent.generic(), "t", model=binding(srv.url), output=out)
    assert r.ok and r.value == {"n": 3} and r.counters["repairs"] == 2
    with FakeServer([text_reply("a"), text_reply("b"), text_reply("c")]) as srv:
        r = run(Agent.generic(), "t", model=binding(srv.url), output=out)
    assert r.status == "failed" and r.error["kind"] == "invalid_reply"


def test_local_only_rejects_remote_binding_before_sending():
    with FakeServer([]) as srv:
        with pytest.raises(PreflightError, match="local_only"):
            run(Agent.generic(), "t", model=binding(srv.url), local_only=True)
        assert srv.requests == []
        with pytest.raises(PreflightError, match="local_only"):
            run(Agent.generic(), "t", model=model(Endpoint("openrouter", api_key="k"), "a/b", local=True),
                local_only=True)


def test_local_only_withholds_unknown_scope_tools(paper):
    ext = Capability("read_excerpt", "d", {"type": "object"}, lambda **k: "x")  # scope unknown
    with FakeServer([text_reply("ok")]) as srv:
        r = run(Agent.load(REVIEWER), "t", model=binding(srv.url, local=True), capabilities=[ext],
                local_only=True)
    assert r.ok and "tools" not in srv.requests[0]
    assert r.run["withheld"][0]["name"] == "read_excerpt"


def test_provider_error_preserved():
    with FakeServer([({"error": {"message": "context length exceeded"}}, 400)]) as srv:
        r = run(Agent.generic(), "t", model=binding(srv.url))
    assert r.status == "failed" and r.error["kind"].startswith("provider:")
    assert "400" in r.error["message"] or "context" in r.error["message"]


def test_two_runs_and_critique(paper):
    with FakeServer([text_reply("review one"), text_reply("critique")]) as srv:
        first = run(Agent.load(REVIEWER), "Review", context=[paper], model=binding(srv.url))
        assert first.ok
        second = run(Agent.load(REVIEWER), "Critique the first review", context=[paper, first],
                     model=binding(srv.url))
    assert second.ok
    msg = srv.requests[1]["messages"][1]["content"]
    assert "review one" in msg and first.run_id in msg


def test_shipped_example_harness(tmp_path, capsys):
    import runpy
    from agentspell.paths import example_path
    p = tmp_path / "paper.md"
    p.write_text("PHF6 text")
    mod = runpy.run_path(str(example_path("harness.py")))
    with FakeServer([text_reply("first"), text_reply("second"), text_reply("critique")]) as srv:
        rc = mod["main"](["--endpoint", "openai_compat", "--base-url", srv.url, "--model", "m", str(p)])
    out = capsys.readouterr().out
    assert rc == 0 and "===== critique: succeeded" in out
    assert "first" in srv.requests[2]["messages"][1]["content"]        # critique sees the first report
    assert "first" not in srv.requests[1]["messages"][1]["content"]    # second review does not
    assert mod["main"](["--endpoint", "openai_compat", "--base-url", srv.url, "--model", "m",
                        "--device-only", str(p)]) == 2              # refused before sending
