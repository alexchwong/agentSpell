#!/usr/bin/env python3
"""Verify a built agentSpell release ZIP: layout, checksums, manifest and no credentials.

    python scripts/check_artifact.py dist/agentspell-0.1.0-abcdef0.zip [--expect-commit SHA]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

REQUIRED = ("SKILL.md", "install.py", "ui.py", "tools/qualify.py", "LICENSE", "MANIFEST.json", "SHA256SUMS",
            "licenses/modelSpell-LICENSE")
SECRET_PATTERNS = [
    re.compile(rb"sk-or-v1-[0-9a-f]{20,}"),
    re.compile(rb"sk-[A-Za-z0-9]{32,}"),
    re.compile(rb"gh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(rb"OPENROUTER_API_KEY\s*=\s*['\"]?[A-Za-z0-9-]{16,}"),
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("zip", type=Path)
    ap.add_argument("--expect-commit")
    args = ap.parse_args(argv)
    problems: list[str] = []
    with zipfile.ZipFile(args.zip) as zf:
        names = zf.namelist()
        tops = {n.split("/", 1)[0] for n in names}
        if tops != {"agentspell"}:
            problems.append(f"ZIP must contain a single agentspell/ directory, found {sorted(tops)}")
        files = {n[len("agentspell/"):]: zf.read(n) for n in names if not n.endswith("/")}
    for req in REQUIRED:
        if req not in files:
            problems.append(f"missing {req}")
    wheels = [n for n in files if n.startswith("wheels/") and n.endswith(".whl")]
    if len(wheels) != 2:
        problems.append(f"expected 2 wheels, found {wheels}")
    if "SHA256SUMS" in files:
        listed = {}
        for line in files["SHA256SUMS"].decode().splitlines():
            digest, name = line.split(None, 1)
            listed[name.strip()] = digest
        for name, data in files.items():
            if name == "SHA256SUMS":
                continue
            if listed.get(name) != hashlib.sha256(data).hexdigest():
                problems.append(f"checksum missing or wrong for {name}")
    if "MANIFEST.json" in files:
        m = json.loads(files["MANIFEST.json"])
        if args.expect_commit and m["source"]["commit"] != args.expect_commit:
            problems.append(f"manifest commit {m['source']['commit']} != expected {args.expect_commit}")
        if m["source"].get("dirty"):
            problems.append("built from a dirty tree")
        ms = m["wheels"]["modelspell"]
        if hashlib.sha256(files[ms["file"]]).hexdigest() != ms["sha256"]:
            problems.append("bundled modelSpell wheel does not match its pinned digest")
    for name, data in files.items():
        for pat in SECRET_PATTERNS:
            if pat.search(data):
                problems.append(f"credential-like string in {name}")
    if problems:
        for p in problems:
            print("FAIL:", p)
        return 1
    print(f"OK: {args.zip.name} ({len(files)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
