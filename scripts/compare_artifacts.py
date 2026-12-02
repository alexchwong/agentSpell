#!/usr/bin/env python3
"""Compare two agentSpell release ZIPs and say which qualifications a difference invalidates.

    python scripts/compare_artifacts.py QUALIFIED.zip NEW.zip

Every file is compared by SHA-256; wheels are compared member by member. Differences are
classified:

- provenance: MANIFEST.json, SHA256SUMS and wheel RECORD (they record commits and digests);
- documentation: README.md, the wheel METADATA long description (generated from README.md), tools/;
- payload: anything else (package code and resources, installer, operator SKILL.md, examples,
  workbench launcher, the modelSpell wheel).

Verdict: ``identical``, ``provenance_only``, ``documentation_only`` or ``payload_changed``. Only
``payload_changed`` requires repeating live qualification, for the areas listed.
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

PROVENANCE = {"MANIFEST.json", "SHA256SUMS"}
DOCS = {"README.md"}


def _files(zip_bytes: bytes, strip: str = "") -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        return {n[len(strip):] if n.startswith(strip) else n: zf.read(n)
                for n in zf.namelist() if not n.endswith("/")}


def _metadata_headers(data: bytes) -> bytes:
    return data.split(b"\n\n", 1)[0]


def _areas(name: str) -> list[str]:
    if name.startswith("wheels/modelspell"):
        return ["self", "api"]
    if name == "SKILL.md":
        return ["self"]
    if name.startswith("agentspell/api_route") or name.startswith("agentspell/resources/ui") or name == "agentspell/ui.py":
        return ["api"] if "api_route" in name else ["workbench"]
    if name.startswith("agentspell/selfroute") or name.startswith("agentspell/cli"):
        return ["self"]
    if name in ("install.py",):
        return ["install"]
    if name == "ui.py":
        return ["workbench"]
    return ["self", "api"]


def compare(a: Path, b: Path) -> dict:
    fa, fb = _files(a.read_bytes(), "agentspell/"), _files(b.read_bytes(), "agentspell/")
    rows = []
    for name in sorted(set(fa) | set(fb)):
        da, db = fa.get(name), fb.get(name)
        if da == db:
            continue
        if name.startswith("wheels/") and name.endswith(".whl") and da is not None and db is not None:
            wa, wb = _files(da), _files(db)
            for m in sorted(set(wa) | set(wb)):
                if wa.get(m) == wb.get(m):
                    continue
                if m.endswith("/RECORD"):
                    kind = "provenance"
                elif m.endswith("/METADATA") and m in wa and m in wb and _metadata_headers(wa[m]) == _metadata_headers(wb[m]):
                    kind = "documentation"
                else:
                    kind = "payload"
                rows.append({"file": f"{name}!{m}", "kind": kind,
                             "areas": _areas(m) if kind == "payload" else []})
            continue
        if name in PROVENANCE:
            kind = "provenance"
        elif name in DOCS or name.startswith("tools/"):
            kind = "documentation"
        else:
            kind = "payload"
        rows.append({"file": name, "kind": kind, "change": "added" if da is None else "removed" if db is None else "modified",
                     "areas": _areas(name) if kind == "payload" else []})
    kinds = {r["kind"] for r in rows}
    verdict = ("identical" if not rows else "payload_changed" if "payload" in kinds
               else "documentation_only" if "documentation" in kinds else "provenance_only")
    areas = sorted({x for r in rows for x in r["areas"]})
    return {"a": str(a), "b": str(b),
            "sha256": {"a": hashlib.sha256(a.read_bytes()).hexdigest(), "b": hashlib.sha256(b.read_bytes()).hexdigest()},
            "verdict": verdict, "requalify": areas, "differences": rows}


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print(__doc__)
        return 2
    rep = compare(Path(argv[0]), Path(argv[1]))
    print(json.dumps(rep, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
