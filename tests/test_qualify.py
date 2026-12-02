"""The qualification script: paired API trial and aggregation (scripted server, no credentials)."""
import json
import runpy

from conftest import QUOTE, REVIEWER, ROOT
from fakeserver import FakeServer, text_reply, tool_reply

from agentspell import Document, advance_self, start_self


def test_paired_api_and_collect(tmp_path, capsys):
    q = runpy.run_path(str(ROOT / "scripts" / "qualify.py"))
    paper = tmp_path / "paper.txt"
    paper.write_text("PHF6 mutations were detected in 3% of carriers.")
    script = [tool_reply([("a", "read_excerpt", {"source": "paper.txt", "query": "3%"})]), text_reply("Plain review."),
              tool_reply([("b", "read_excerpt", {"source": "paper.txt", "query": "3%"})]),
              text_reply('Finding: "PHF6 mutations were detected in 3%" [paper.txt]')]
    with FakeServer(script) as srv:
        rc = q["main"](["api", "--endpoint", "openai_compat", "--base-url", srv.url, "--model", "m",
                        "--out", str(tmp_path / "api"), str(paper)])
    assert rc == 0
    doc = Document("paper.txt", paper.read_text(), inline=False)
    jobs = []
    for name, skills in (("self-no", []), ("self-yes", [QUOTE])):
        ex = start_self(REVIEWER, "t", job_dir=tmp_path / name, context=[doc], grant=["read_excerpt"], skills=skills)
        advance_self(ex.job_dir, {"run_id": ex.run_id, "turn_id": "t1", "type": "final", "text": "ok"})
        jobs.append(ex.job_dir)
    capsys.readouterr()
    out = tmp_path / "report.json"
    rc = q["main"](["collect", "--label", "test", "--out", str(out),
                    "--job", str(tmp_path / "api" / "noskill"), "--job", str(tmp_path / "api" / "skill"),
                    "--job", jobs[0], "--job", jobs[1]])
    rep = json.loads(out.read_text())
    assert rc == 0 and len(rep["runs"]) == 4
    api_skill = rep["runs"][1]
    assert api_skill["procedure_in_instructions"] == {"quote-evidence": True}
    assert api_skill["quote_audit"]["counts"]["exact"] == 1 and api_skill["tool_calls"][0]["matches"] == 1
    assert {p["route"] for p in rep["pairs"]} == {"modelspell", "self"}
    for p in rep["pairs"]:
        assert p["same_tools"] and p["same_output_contract"] and p["procedure_only_when_selected"]


def test_check_verdict(tmp_path, capsys):
    q = runpy.run_path(str(ROOT / "scripts" / "qualify.py"))
    paper = tmp_path / "paper.txt"
    paper.write_text("PHF6 mutations were detected in 3% of carriers.")
    script = [text_reply("Plain review."),
              tool_reply([("x", "read_excerpt", {"source": "paper.txt", "query": "3%"})]),
              text_reply('Finding: "PHF6 mutations were detected in 3%" [paper.txt]')]
    with FakeServer(script) as srv:
        assert q["main"](["api", "--endpoint", "openai_compat", "--base-url", srv.url, "--model", "m",
                          "--out", str(tmp_path / "api"), str(paper)]) == 0
    rep = tmp_path / "r.json"
    q["main"](["collect", "--job", str(tmp_path / "api" / "noskill"), "--job", str(tmp_path / "api" / "skill"),
               "--out", str(rep)])
    capsys.readouterr()
    assert q["main"](["check", str(rep)]) == 0
    assert "G6: PASS" in capsys.readouterr().out
