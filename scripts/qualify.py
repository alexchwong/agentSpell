#!/usr/bin/env python3
"""Qualification helpers: run the paired API trial, and aggregate every trial into one JSON report.

    # paired API trial (with and without the quote-evidence skill) on OpenRouter.
    # In an extracted release this file is agentspell/tools/qualify.py: run it with agentspell/.venv/bin/python.
    OPENROUTER_API_KEY=... python scripts/qualify.py api --model <author/slug> --provider <slug> \
        --out qual/api paper1.txt paper2.txt ...

    # aggregate: deterministic suite + any job directories (self or API) into one report
    python scripts/qualify.py collect --pytest --label "PR #1 candidate <sha>" \
        --job qual/api/noskill --job qual/api/skill --job <self-noskill-job> --job <self-skill-job> \
        --out qual/report.json

Secrets are never read into the report; error text is sanitised. A failed attempt stays in the
report as a failed attempt; rerun into a new directory rather than overwriting.
"""
from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASK = "Discuss the role of PHF6 in clonal haematopoiesis (CHIP)."


def cmd_api(args) -> int:
    from agentspell import Agent, Document, Limits, excerpt_reader, model, run
    from agentspell.paths import example_path
    from modelspell import Endpoint
    docs = [Document.from_path(p, inline=False) for p in args.papers]
    settings = {"max_tokens": args.max_tokens}
    if args.provider:
        settings["provider"] = {"order": [args.provider], "allow_fallbacks": False}
    if args.reasoning:
        settings["reasoning"] = args.reasoning
    binding = model(Endpoint(args.endpoint, base_url=args.base_url), args.model,
                    rate_limit_retries=args.rate_limit_retries, **settings)
    reviewer = Agent.load(example_path("reviewer/AGENT.md"))
    skill = example_path("skills/quote-evidence/SKILL.md")
    out = Path(args.out)
    code = 0
    for name, skills in (("noskill", []), ("skill", [skill])):
        jd = out / name
        if jd.exists():
            sys.exit(f"{jd} exists: use a new --out for a fresh attempt")
        r = run(reviewer, args.task, model=binding, context=docs, capabilities=[excerpt_reader(docs)],
                skills=skills, limits=Limits(), job_dir=jd)
        print(json.dumps({"variant": name, "status": r.status, "run_id": r.run_id, "error": r.error}))
        code |= 0 if r.ok else 1
    return code


def _job_entry(jd: Path) -> dict:
    from agentspell.audit import audit_job
    from agentspell._util import read_json, sanitise_error
    entry: dict = {"job_dir": str(jd)}
    try:
        res = read_json(jd / "result.json")
    except Exception as e:
        return {**entry, "status": "no_result", "error": sanitise_error(e)}
    run = res.get("run", {})
    t1 = jd / "requests" / "t1.json"
    if t1.is_file():
        instructions = read_json(t1)["instructions"]
    elif (jd / "instructions.txt").is_file():
        instructions = (jd / "instructions.txt").read_text(encoding="utf-8")
    else:
        instructions = None
    skills = [s["name"] for s in res.get("skills", [])]
    entry.update({
        "run_id": res.get("run_id"), "route": res.get("route"), "status": res.get("status"),
        "error": res.get("error"), "partial": res.get("partial"),
        "agent": res.get("agent"), "skills": res.get("skills"),
        "procedure_in_instructions": None if instructions is None else {
            s: f"Selected procedure {i}: {s}" in instructions for i, s in enumerate(skills, 1)},
        "tools_offered": [c["name"] for c in run.get("capabilities", [])],
        "output_contract": run.get("output"), "limits": run.get("limits"),
        "local_only": run.get("local_only"), "route_info": run.get("route_info"),
        "documents": [{k: d[k] for k in ("label", "chars", "sha256")} for d in run.get("documents", [])],
        "counters": res.get("counters"), "usage": res.get("usage"), "cost": res.get("cost"),
        "tool_calls": [{"id": o["id"], "name": o["name"], "arguments": o.get("arguments"), "status": o["status"],
                        "matches": (o.get("meta") or {}).get("matches"), "delivered_chars": o.get("delivered_chars")}
                       for o in res.get("outputs", [])],
        "answer_chars": len(res.get("text") or ""),
        "quote_audit": {k: v for k, v in audit_job(jd).items() if k in ("counts", "quotes")},
    })
    return entry


def _pairs(jobs: list[dict]) -> list[dict]:
    """Compare runs that share route and evidence but differ in skills: the contract must match."""
    out = []
    by_route: dict[str, list[dict]] = {}
    for j in jobs:
        if j.get("status") != "no_result":
            by_route.setdefault(j["route"], []).append(j)
    for route, js in by_route.items():
        base = [j for j in js if not j["skills"]]
        withs = [j for j in js if j["skills"]]
        for a in base:
            for b in withs:
                if [d["sha256"] for d in a["documents"]] != [d["sha256"] for d in b["documents"]]:
                    continue
                out.append({"route": route, "without": a["run_id"], "with": b["run_id"],
                            "same_agent": a["agent"]["sha256"] == b["agent"]["sha256"],
                            "same_tools": a["tools_offered"] == b["tools_offered"],
                            "same_output_contract": a["output_contract"] == b["output_contract"],
                            "same_limits": a["limits"] == b["limits"],
                            "procedure_only_when_selected": (a["procedure_in_instructions"] in ({}, None))
                            and all((b["procedure_in_instructions"] or {}).values())})
    return out


def _source() -> dict:
    """Identify the build: MANIFEST.json in an extracted release, else the git checkout."""
    m = ROOT / "MANIFEST.json"
    if m.is_file():
        d = json.loads(m.read_text(encoding="utf-8"))
        return {"from": "release MANIFEST.json", **d.get("source", {}),
                "agentspell_wheel_sha256": d.get("wheels", {}).get("agentspell", {}).get("sha256")}
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                                check=True).stdout.strip()
    except Exception:
        commit = None
    return {"from": "git checkout", "commit": commit}


def cmd_collect(args) -> int:
    from agentspell import __version__
    import modelspell
    report: dict = {
        "format": "agentspell.qualification/1", "label": args.label,
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "agentspell": __version__, "modelspell": modelspell.__version__,
        "python": platform.python_version(), "platform": platform.platform(),
        "source": _source(),
    }
    if args.pytest and not (ROOT / "tests").is_dir():
        report["deterministic"] = {"skipped": "no tests/ here (extracted release); CI covers the offline suite"}
    elif args.pytest:
        p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=ROOT,
                           capture_output=True, text=True)
        report["deterministic"] = {"returncode": p.returncode,
                                   "summary": (p.stdout.strip().splitlines() or [""])[-1]}
    jobs = [_job_entry(Path(j).resolve()) for j in args.job or []]
    report["runs"] = jobs
    report["pairs"] = _pairs(jobs)
    report["notes"] = ["Quote matches show the words were delivered, not that they support a finding.",
                       "Model quality and adherence are reported for the specific host or model exercised."]
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    ok = report.get("deterministic", {}).get("returncode", 0) in (0, None) and all(j.get("status") == "succeeded" for j in jobs)
    return 0 if ok else 1


def cmd_models(args) -> int:
    from modelspell import Endpoint, list_models
    ms = [m for m in list_models(Endpoint("openrouter"))
          if m.supports_tools and (m.context_length or 0) >= args.min_context
          and (args.free or not m.id.endswith(":free"))]
    print(f"{'model (author/slug)':55} {'context':>9}  US$ per 1M tokens in / out")
    for m in sorted(ms, key=lambda m: m.id):
        pr = m.pricing
        cost = "" if not pr or pr.prompt is None else f"{pr.prompt * 1e6:8.2f} / {(pr.completion or 0) * 1e6:.2f}"
        print(f"{m.id:55} {m.context_length or 0:>9}  {cost}")
    print(f"{len(ms)} tool-capable models with context >= {args.min_context}")
    return 0


def cmd_providers(args) -> int:
    from modelspell import Endpoint, list_providers
    ps = list_providers(Endpoint("openrouter"), args.model)
    print(f"{'provider slug':32} {'tools':6} {'context':>9}  name")
    for p in ps:
        tools = "tools" if "tools" in p.supported_parameters else "-"
        print(f"{str(p.slug):32} {tools:6} {p.context_length or 0:>9}  {p.name}")
    ok = [p.slug for p in ps if p.slug and "tools" in p.supported_parameters]
    print(f"use one of: {', '.join(ok)}" if ok else "no provider supports tools for this model: choose another model")
    return 0 if ok else 1


def cmd_check(args) -> int:
    """G6 verdict from a collect report of the paired API runs."""
    r = json.loads(Path(args.report).read_text(encoding="utf-8"))
    runs = [x for x in r["runs"] if x.get("route") == "modelspell"]
    ok = True
    for x in runs:
        skills = [s["name"] for s in x.get("skills") or []] or ["(no skill)"]
        c = x.get("counters") or {}
        q = (x.get("quote_audit") or {}).get("counts", {})
        print(f"{x['status']:16} {','.join(skills):16} turns={c.get('turns')} tool_calls={c.get('tool_calls')} "
              f"quotes exact={q.get('exact')} normalised={q.get('normalised')} "
              f"dehyphenated={q.get('dehyphenated')} unmatched={q.get('unmatched')}")
        ok &= x["status"] == "succeeded"
    pairs = [p for p in r.get("pairs", []) if p["route"] == "modelspell"]
    for p in pairs:
        checks = {k: v for k, v in p.items() if k.startswith(("same", "procedure"))}
        print("pair:", "  ".join(f"{k}={v}" for k, v in checks.items()))
        ok &= all(checks.values())
    skill = [x for x in runs if x.get("skills")]
    quoted = bool(skill) and sum((skill[0]["quote_audit"]["counts"].get(k) or 0) for k in ("exact", "normalised")) > 0
    ok &= len(runs) == 2 and len(pairs) == 1 and quoted
    print("G6:", "PASS" if ok else "NOT PASSED (keep this attempt and see the troubleshooting table)")
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("api")
    a.add_argument("papers", nargs="+", type=Path)
    a.add_argument("--endpoint", default="openrouter", choices=["openrouter", "lmstudio", "openai_compat"])
    a.add_argument("--base-url")
    a.add_argument("--model", required=True)
    a.add_argument("--provider")
    a.add_argument("--reasoning", choices=["off", "low", "medium", "high"])
    a.add_argument("--max-tokens", type=int, default=6000)
    a.add_argument("--rate-limit-retries", type=int, default=2)
    a.add_argument("--task", default=TASK)
    a.add_argument("--out", required=True)
    a.set_defaults(fn=cmd_api)
    c = sub.add_parser("collect")
    c.add_argument("--job", action="append")
    c.add_argument("--pytest", action="store_true")
    c.add_argument("--label", default="")
    c.add_argument("--out")
    c.set_defaults(fn=cmd_collect)
    m = sub.add_parser("models", help="list tool-capable OpenRouter models")
    m.add_argument("--min-context", type=int, default=128000)
    m.add_argument("--free", action="store_true", help="include :free variants")
    m.set_defaults(fn=cmd_models)
    pv = sub.add_parser("providers", help="list a model's OpenRouter providers and their tool support")
    pv.add_argument("model")
    pv.set_defaults(fn=cmd_providers)
    k = sub.add_parser("check", help="G6 verdict from a collect report")
    k.add_argument("report")
    k.set_defaults(fn=cmd_check)
    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except Exception as e:  # report cleanly; never print credentials
        from agentspell._util import sanitise_error
        print(f"error: {sanitise_error(e, 1000)}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
