#!/usr/bin/env python3
"""Example harness: two independent reviews, then an informed critique of the first.

    python harness.py --endpoint openrouter --model <author/slug> --provider <slug> paper1.md paper2.md
    python harness.py --endpoint lmstudio --model <key> --local --device-only paper1.md

The only difference between the independent second review and the critique is one caller
decision: whether the first report is included as context. Needs OPENROUTER_API_KEY in the
environment for OpenRouter. ``--device-only`` refuses, before anything is sent, any model
binding not declared local.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from agentspell import Agent, Document, excerpt_reader, model, run
from agentspell.paths import example_path
from modelspell import Endpoint


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("papers", nargs="+", type=Path)
    ap.add_argument("--endpoint", choices=["openrouter", "lmstudio", "openai_compat"], required=True)
    ap.add_argument("--base-url")
    ap.add_argument("--model", required=True)
    ap.add_argument("--provider", help="OpenRouter provider slug to pin (required for tool turns)")
    ap.add_argument("--max-tokens", type=int, default=4000)
    ap.add_argument("--local", action="store_true", help="declare the endpoint inside the local boundary")
    ap.add_argument("--device-only", action="store_true", help="refuse to send the papers to a non-local binding")
    ap.add_argument("--question", default="Discuss the role of PHF6 in clonal haematopoiesis (CHIP).")
    args = ap.parse_args(argv)

    settings = {"max_tokens": args.max_tokens}
    if args.provider:
        settings["provider"] = {"order": [args.provider], "allow_fallbacks": False}
    binding = model(Endpoint(args.endpoint, base_url=args.base_url), args.model, local=args.local, **settings)
    if args.device_only and (not binding.local or args.endpoint == "openrouter"):
        print("refused: --device-only papers may go only to a binding declared local; nothing was sent",
              file=sys.stderr)
        return 2

    papers = [Document.from_path(p, inline=False) for p in args.papers]
    reviewer = Agent.load(example_path("reviewer/AGENT.md"))
    reader = excerpt_reader(papers)
    common = dict(model=binding, capabilities=[reader], local_only=args.device_only)

    first = run(reviewer, args.question, context=papers, **common)
    second = run(reviewer, args.question, context=papers, **common)        # independent review
    print(json.dumps({"first": first.status, "second": second.status}))
    if not first.ok:
        print(f"first review did not succeed ({first.status}): {first.error}", file=sys.stderr)
        return 1
    critique = run(reviewer, "Critique the first review against the evidence.",
                   context=[*papers, first], **common)                    # informed critique
    for label, r in (("first", first), ("second", second), ("critique", critique)):
        print(f"\n===== {label}: {r.status} (run {r.run_id}) =====")
        print("context:", [d["label"] for d in r.run["documents"]])
        print(r.text or r.error)
    return 0 if critique.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
