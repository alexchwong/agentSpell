"""agentspell command line. Every command prints one JSON document on stdout.

Exit codes: 0 pending request, success or duplicate notice; 1 run ended without success;
2 invalid input or preflight failure (nothing ran); 3 reply refused (nothing consumed).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ._version import __version__
from .documents import Document
from .engine import Limits
from .errors import AgentSpellError, DefinitionError, PreflightError, SchemaError, SubmissionError
from .selfroute import SELF_LIMITS


def _emit(obj) -> None:
    sys.stdout.write(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _fail(kind: str, message: str, code: int, **extra) -> int:
    _emit({"error": {"kind": kind, "message": message, **extra}})
    return code


def _read_text_file(path: str) -> str:
    p = Path(path)
    data = p.read_bytes()
    if data[:5] == b"%PDF-" or b"\x00" in data[:4096]:
        raise PreflightError(f"{p}: binary file (PDF or similar); convert it to UTF-8 text first")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise PreflightError(f"{p}: not UTF-8 text") from None


def _documents(context, documents) -> list[Document]:
    docs: list[Document] = []
    seen: dict[str, int] = {}
    for paths, inline in ((context or [], True), (documents or [], False)):
        for path in paths:
            name = Path(path).name
            seen[name] = seen.get(name, 0) + 1
            label = name if seen[name] == 1 else f"{name} ({seen[name]})"
            docs.append(Document(label, _read_text_file(path), inline))
    return docs


def _task(args) -> str:
    if args.task_file:
        return _read_text_file(args.task_file)
    return args.task or ""


def _limits(args, base: Limits) -> Limits:
    d = base.to_dict()
    for k in d:
        v = getattr(args, k, None)
        if v is not None:
            d[k] = v
    return Limits(**d)


def _output(args):
    if not args.output_schema:
        return None
    return {"type": "json", "schema": json.loads(_read_text_file(args.output_schema))}


def _common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--agent", required=True, help="path to AGENT.md, or 'generic'")
    t = p.add_mutually_exclusive_group(required=True)
    t.add_argument("--task")
    t.add_argument("--task-file")
    p.add_argument("--context", action="append", metavar="FILE", help="evidence shown in full (repeatable)")
    p.add_argument("--document", action="append", metavar="FILE",
                   help="evidence listed by name only, readable through read_excerpt (repeatable)")
    p.add_argument("--skill", action="append", metavar="PATH", help="worker SKILL.md, in order (repeatable)")
    p.add_argument("--grant", action="append", metavar="NAME", help="built-in capability to grant: read_excerpt")
    p.add_argument("--capability", action="append", metavar="MODULE:ATTR", help="import Capability objects")
    p.add_argument("--output-schema", metavar="FILE", help="JSON Schema file: require a JSON final answer")
    p.add_argument("--local-only", action="store_true")
    for k in ("max_turns", "max_tool_calls_per_turn", "max_repairs", "max_tool_result_chars"):
        p.add_argument("--" + k.replace("_", "-"), dest=k, type=int)
    p.add_argument("--max-seconds", dest="max_seconds", type=float)


def _job(args) -> Path:
    p = Path(args.job or ".").resolve()
    if not (p / "job.json").is_file():
        raise PreflightError(f"{p} is not a job directory; run from the job directory or pass --job DIR")
    return p


def _exchange_out(ex) -> int:
    _emit(ex.to_dict())
    if ex.status == "pending" or ex.status == "succeeded":
        return 0
    if ex.status in ("running", "waiting"):
        return 0
    return 1


def cmd_start(args) -> int:
    from .selfroute import start_self
    docs = _documents(args.context, args.document)
    ex = start_self(args.agent, _task(args), job_dir=args.job_dir, jobs_root=args.jobs_root, context=docs,
                    grant=args.grant or (), capabilities=args.capability or (), skills=args.skill or (),
                    output=_output(args), limits=_limits(args, SELF_LIMITS), local_only=args.local_only,
                    host=args.host, view=args.view)
    return _exchange_out(ex)


def cmd_advance(args) -> int:
    from .selfroute import advance_self
    raw = sys.stdin.buffer.read() if args.reply == "-" else Path(args.reply).read_bytes()
    try:
        ex = advance_self(_job(args), raw, capabilities=None, view="full" if args.full else "compact")
    except SubmissionError as e:
        return _fail(f"reply_refused:{e.kind}", str(e), 3, pending_turn=e.pending_turn,
                     hint="nothing was consumed or executed; run `agentspell show` for the outstanding request")
    return _exchange_out(ex)


def cmd_show(args) -> int:
    from .selfroute import show_self
    return _exchange_out(show_self(_job(args), view="compact" if args.compact else "full"))


def cmd_stop(args) -> int:
    from .selfroute import stop_self
    _emit(stop_self(_job(args)).to_dict())
    return 0


def cmd_result(args) -> int:
    from .result import TERMINAL
    from .selfroute import progress_self, result_self
    job = _job(args)
    r = result_self(job)
    if r is None:
        progress = progress_self(job)
        if progress["status"] not in TERMINAL:
            _emit(progress)
            return 0
        # A concurrent advance can finish between the two reads.
        r = result_self(job)
        if r is None:
            return _fail("no_result", "terminal result is not available; retry `agentspell result`", 1)
    _emit(r.to_dict(events=not args.no_events))
    return 0 if r.ok else 1


def cmd_run(args) -> int:
    from modelspell import Endpoint
    from .api_route import model, run
    from .capabilities import excerpt_reader
    docs = _documents(args.context, args.document)
    caps = []
    for g in args.grant or ():
        if g != "read_excerpt":
            raise PreflightError(f"unknown built-in capability {g!r}")
        caps.append(excerpt_reader(docs))
    for ref in args.capability or ():
        from .selfroute import _import_caps
        caps.extend(_import_caps(ref))
    settings = {}
    for k in ("reasoning", "max_tokens", "temperature"):
        if getattr(args, k) is not None:
            settings[k] = getattr(args, k)
    if args.provider:
        settings["provider"] = {"order": [args.provider], "allow_fallbacks": False}
    binding = model(Endpoint(args.endpoint, base_url=args.base_url), args.model, local=args.local,
                    rate_limit_retries=args.rate_limit_retries, **settings)
    r = run(args.agent, _task(args), model=binding, context=docs, capabilities=caps, skills=args.skill or (),
            output=_output(args), limits=_limits(args, Limits()), local_only=args.local_only,
            job_dir=args.job_dir)
    _emit(r.to_dict(events=not args.no_events))
    return 0 if r.ok else 1


def cmd_audit_quotes(args) -> int:
    from .audit import audit_job
    if args.result and not args.job:
        report = audit_job(None, args.result)          # standalone result: tool results only
    else:
        report = audit_job(_job(args), args.result)    # --job DIR, or the current directory
    _emit(report)
    return 0


def cmd_ui(args) -> int:
    from .ui import serve
    serve(port=args.port, workdir=args.workdir, open_browser=args.open)
    return 0


def cmd_examples(args) -> int:
    from .paths import example_path, resource_root
    _emit({"generic_agent": str(resource_root() / "agents" / "generic" / "AGENT.md"),
           "reviewer_agent": str(example_path("reviewer/AGENT.md")),
           "quote_evidence_skill": str(example_path("skills/quote-evidence/SKILL.md")),
           "harness": str(example_path("harness.py"))})
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="agentspell", description="Run one agent on one assignment.")
    ap.add_argument("--version", action="version", version=f"agentspell {__version__}")
    sub = ap.add_subparsers(dest="cmd")

    s = sub.add_parser("start", help="start a self-route job and print its first request")
    _common(s)
    s.add_argument("--host", help="name of the host answering turns (recorded)")
    s.add_argument("--job-dir")
    s.add_argument("--jobs-root", help="parent for a new job directory (default ./agentspell-jobs)")
    s.add_argument("--view", choices=["full", "compact"], default="full")
    s.set_defaults(fn=cmd_start)

    a = sub.add_parser("advance", help="submit one reply; print the next request or the result")
    a.add_argument("--reply", required=True, help="reply JSON file, or - for stdin")
    a.add_argument("--job", help="job directory (default: current directory)")
    a.add_argument("--full", action="store_true", help="print the next request in full view")
    a.set_defaults(fn=cmd_advance)

    sh = sub.add_parser("show", help="print the outstanding request (full view) or the result")
    sh.add_argument("--job")
    sh.add_argument("--compact", action="store_true")
    sh.set_defaults(fn=cmd_show)

    st = sub.add_parser("stop", help="request Stop: no further dispatch or model turns")
    st.add_argument("--job")
    st.set_defaults(fn=cmd_stop)

    rs = sub.add_parser("result", help="print the terminal result")
    rs.add_argument("--job")
    rs.add_argument("--no-events", action="store_true")
    rs.set_defaults(fn=cmd_result)

    r = sub.add_parser("run", help="run through modelSpell (API route) and print the result")
    _common(r)
    r.add_argument("--endpoint", choices=["openrouter", "lmstudio", "openai_compat"], required=True)
    r.add_argument("--base-url")
    r.add_argument("--model", required=True)
    r.add_argument("--provider", help="OpenRouter provider slug to pin (required with tools)")
    r.add_argument("--reasoning", choices=["off", "low", "medium", "high"])
    r.add_argument("--max-tokens", type=int)
    r.add_argument("--temperature", type=float)
    r.add_argument("--rate-limit-retries", type=int, default=0)
    r.add_argument("--local", action="store_true", help="declare the endpoint inside the local boundary")
    r.add_argument("--job-dir", help="also persist the run record here")
    r.add_argument("--no-events", action="store_true")
    r.set_defaults(fn=cmd_run)

    aq = sub.add_parser("audit-quotes", help="match quotes in the final answer against delivered evidence")
    aq.add_argument("--job", help="finished job directory (default: the current directory)")
    aq.add_argument("--result", help="a result.json file; on its own it audits against tool results only "
                                     "(inline documents need the job directory)")
    aq.set_defaults(fn=cmd_audit_quotes)

    u = sub.add_parser("ui", help="start the browser workbench on 127.0.0.1")
    u.add_argument("--port", type=int, default=0, help="port (default: any free port)")
    u.add_argument("--workdir", default="agentspell-ui", help="uploads and job directories (default ./agentspell-ui)")
    u.add_argument("--open", action="store_true", help="open the URL in a browser")
    u.set_defaults(fn=cmd_ui)

    e = sub.add_parser("examples", help="print paths of the packaged agents, skill and harness")
    e.set_defaults(fn=cmd_examples)
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    if not getattr(args, "fn", None):
        ap.print_help(sys.stdout)
        return 0
    try:
        return args.fn(args)
    except (DefinitionError, PreflightError, SchemaError) as e:
        return _fail(type(e).__name__, str(e), 2)
    except AgentSpellError as e:
        return _fail(type(e).__name__, str(e), 2)
    except (OSError, ValueError) as e:
        return _fail(type(e).__name__, str(e), 2)
