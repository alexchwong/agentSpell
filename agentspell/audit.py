"""Post-run quote audit: match quoted passages in a final answer against the evidence the run
actually delivered (tool results with status ``ok`` and inline documents).

Each quote is classified as:

- ``exact``: a literal substring of one delivered evidence item;
- ``normalised``: matches after Unicode NFKC, quote/dash unification and whitespace collapsing;
- ``dehyphenated``: matches only after also joining line-break hyphens (``"recon-\\nstitution"``);
  flagged for human inspection;
- ``unmatched``: none of the above. Quotes containing an ellipsis are checked segment by segment.

A match shows only that the words were delivered, never that they support the finding.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from ._util import read_json

_QUOTE_RE = re.compile(r'"([^"\n]{12,}?)"|“([^”]{12,}?)”')
_ELLIPSIS_RE = re.compile(r"\s*(?:\.\.\.|…|\[\.\.\.\]|\[…\])\s*")
_MAP = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", "‐": "-",
                      "‑": "-", "−": "-", " ": " "})
_HEADER_RE = re.compile(r"^\[source=[^\]]*\]\n?", re.M)


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s).translate(_MAP)
    return re.sub(r"\s+", " ", s).strip()


def _dehyph(s: str) -> str:
    return re.sub(r"(\w)-\s+(\w)", r"\1\2", s)


def extract_quotes(text: str, min_words: int = 3) -> list[str]:
    out = []
    for m in _QUOTE_RE.finditer(text or ""):
        q = (m.group(1) or m.group(2)).strip()
        if len(q.split()) >= min_words:
            out.append(q)
    return out


def evidence_from(result: dict, job_dir: Path | None = None) -> list[dict]:
    items = []
    for o in result.get("outputs", []):
        if o.get("status") == "ok" and isinstance(o.get("content"), str):
            items.append({"id": o["id"], "kind": "tool_result", "name": o.get("name"),
                          "text": _HEADER_RE.sub("", o["content"])})
    if job_dir is not None and (job_dir / "job.json").is_file():
        job = read_json(job_dir / "job.json")
        for d in job.get("documents", []):
            if d.get("inline"):
                items.append({"id": d["label"], "kind": "inline_document",
                              "text": (job_dir / d["file"]).read_text(encoding="utf-8")})
    return items


def _match(segment: str, items: list[dict]) -> tuple[str, list[str]]:
    exact = [i["id"] for i in items if segment in i["text"]]
    if exact:
        return "exact", exact
    ns = _norm(segment)
    norm = [i["id"] for i in items if ns in _norm(i["text"])]
    if norm:
        return "normalised", norm
    ds = _norm(_dehyph(segment))
    deh = [i["id"] for i in items if ds in _norm(_dehyph(i["text"]))]
    if deh:
        return "dehyphenated", deh
    return "unmatched", []


_RANK = {"exact": 0, "normalised": 1, "dehyphenated": 2, "unmatched": 3}


def audit(text: str, items: list[dict]) -> dict:
    quotes = []
    for q in extract_quotes(text):
        segs = [s for s in _ELLIPSIS_RE.split(q) if len(s.split()) >= 2] or [q]
        results = [_match(s, items) for s in segs]
        worst = max((r[0] for r in results), key=_RANK.get)
        quotes.append({"quote": q, "status": worst, "elided": len(segs) > 1,
                       "segments": [{"text": s, "status": r[0], "evidence_ids": r[1]}
                                    for s, r in zip(segs, results)]})
    counts = {k: sum(1 for q in quotes if q["status"] == k) for k in _RANK}
    return {"format": "agentspell.quote_audit/1", "quotes": quotes, "counts": counts,
            "evidence_items": len(items),
            "note": "A match shows the words were delivered to the agent, not that they support the finding."}


def audit_job(job_dir: str | Path | None = None, result_file: str | Path | None = None) -> dict:
    """Audit a finished run. With ``job_dir`` the evidence includes the job's inline documents;
    with only ``result_file`` it is the delivered tool results alone."""
    if job_dir is None and result_file is None:
        raise ValueError("audit_job needs a job directory or a result file")
    jd = Path(job_dir).resolve() if job_dir is not None else None
    if jd is not None and not jd.is_dir():
        raise FileNotFoundError(f"{jd}: no such job directory")
    rf = Path(result_file).resolve() if result_file is not None else jd / "result.json"
    if not rf.is_file():
        where = f"{jd} has no result.json (has the run finished?)" if result_file is None else f"{rf}: no such result file"
        raise FileNotFoundError(where)
    result = read_json(rf)
    report = audit(result.get("text") or "", evidence_from(result, jd))
    report.update(run_id=result.get("run_id"), status=result.get("status"),
                  job_dir=str(jd) if jd else None, result_file=str(rf),
                  evidence_scope="tool results and inline documents" if jd else "tool results only")
    return report
