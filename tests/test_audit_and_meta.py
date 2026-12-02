"""Quote audit, excerpt metadata (match counts, page locators) and permissive labels."""
import json
from pathlib import Path

from conftest import REVIEWER

from agentspell import Document, advance_self, excerpt_reader, start_self
from agentspell.audit import audit, audit_job, extract_quotes


def test_excerpt_meta_and_pages():
    text = "Page one intro.\fPage two: PHF6 loss enhanced reconstitution.\fPage three."
    read = excerpt_reader([Document("p.txt", text)]).func
    hit = read(source="p.txt", query="phf6", length=20)
    assert hit.meta["matches"] == 1 and hit.meta["passages"][0]["pages"] == [2, 2]
    assert "page=2" in hit.content
    miss = read(source="p.txt", query="absent")
    assert miss.meta["matches"] == 0 and "no match" in miss.content
    plain = excerpt_reader([Document("q.txt", "no pages")]).func(source="q.txt", query="pages")
    assert plain.meta["passages"][0]["pages"] is None and "page" not in plain.content.split("]")[0]


def test_audit_classifies_matches():
    items = [{"id": "t1.c1", "text": "The clones showed sustained haematopoietic recon-\nstitution in recipients.\n"
                                    "PHF6 was a “secondary hit” rather than founder."}]
    text = ('Finding: "The clones showed sustained haematopoietic" (exact). '
            'Also "PHF6 was a \\"secondary hit\\" rather" no. '
            '"showed  sustained   haematopoietic" spacing. '
            '"sustained haematopoietic reconstitution in recipients" hyphen. '
            '"PHF6 is the founder mutation always" invented. '
            '"The clones showed sustained ... in recipients" elided.')
    r = audit(text, items)
    st = {q["quote"]: q["status"] for q in r["quotes"]}
    assert st["The clones showed sustained haematopoietic"] == "exact"
    assert st["showed  sustained   haematopoietic"] == "normalised"
    assert st["sustained haematopoietic reconstitution in recipients"] == "dehyphenated"
    assert st["PHF6 is the founder mutation always"] == "unmatched"
    el = [q for q in r["quotes"] if q["elided"]][0]
    assert el["status"] == "exact" and len(el["segments"]) == 2
    assert extract_quotes('a “curly quoted phrase here” b') == ["curly quoted phrase here"]


def test_self_job_with_parenthesised_label_and_audit(tmp_path):
    doc = Document("41375_2024_Article_2340(1).txt", "PHF6 mutations were detected in 3% of carriers.", inline=False)
    ex = start_self(REVIEWER, "t", job_dir=tmp_path / "j", context=[doc], grant=["read_excerpt"])
    ex = advance_self(ex.job_dir, {"run_id": ex.run_id, "turn_id": "t1", "type": "tool_calls",
                                   "calls": [{"name": "read_excerpt",
                                              "arguments": {"source": doc.label, "query": "nothing-here"}},
                                             {"name": "read_excerpt",
                                              "arguments": {"source": doc.label, "query": "3%"}}]})
    done = advance_self(ex.job_dir, {"run_id": ex.run_id, "turn_id": "t2", "type": "final",
                                     "text": 'Answer: "PHF6 mutations were detected in 3%" [41375_2024_Article_2340(1).txt]'})
    outs = done.result.outputs
    assert [o["meta"]["matches"] for o in outs] == [0, 1] and all(o["status"] == "ok" for o in outs)
    rep = audit_job(ex.job_dir)
    assert rep["counts"]["exact"] == 1 and rep["quotes"][0]["segments"][0]["evidence_ids"] == ["t1.c2"]
    snap = list((Path(ex.job_dir) / "snapshot" / "context").iterdir())[0].name
    assert "(" not in snap and "/" not in snap
