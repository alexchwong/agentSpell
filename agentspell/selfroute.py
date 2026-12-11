"""The self route: the active coding assistant answers every model turn through the CLI.

One job directory holds the run. ``start_self`` stages the exact definitions and evidence,
prepares turn 1 and returns its request. The host answers with one JSON reply; ``advance_self``
claims it atomically, dispatches admitted tools through the shared runner and returns the
next request or the terminal result. ``show_self`` re-delivers the outstanding request in
full after a lost context or restart. ``stop_self`` prevents any further dispatch.
"""
from __future__ import annotations

import contextlib
import importlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ._util import (atomic_write, exclusive_create, now_iso, read_json, sanitise_error, write_json)
from .agent import Agent
from .capabilities import Capability, excerpt_reader
from .documents import Document
from .engine import Call, Job, Limits, Reply, RunSpec, new_state
from .errors import CapabilityError, PreflightError, SubmissionError
from .prepare import prepare
from .result import TERMINAL, RunResult
from .skills import WorkerSkill
from .store import DirStore

REQUEST_FORMAT = "agentspell.self.request/1"
JOB_FORMAT = "agentspell.job/1"
BUILTINS = ("read_excerpt",)
ITEM_INLINE_LIMIT = 6000      # characters per message shown inline in a printed view
VIEW_BUDGET = 24000           # characters of message content per printed view
SELF_LIMITS = Limits(max_seconds=7200.0)

try:
    import fcntl  # POSIX (Linux, macOS, WSL2)
except ImportError:  # pragma: no cover
    fcntl = None


@dataclass
class Exchange:
    """What one self-route operation returns: a pending request or a terminal result."""

    run_id: str
    status: str                      # "pending" or a terminal status
    request: dict | None = None
    result: RunResult | None = None
    notice: str | None = None
    job_dir: str | None = None

    def to_dict(self) -> dict:
        d = {"run_id": self.run_id, "status": self.status, "job_dir": self.job_dir}
        if self.notice:
            d["notice"] = self.notice
        if self.request is not None:
            d["request"] = self.request
        if self.result is not None:
            d["result"] = self.result.to_dict(events=False)
        return d


@contextlib.contextmanager
def _locked(job_dir: Path, blocking: bool = True):
    path = Path(job_dir) / "lock"
    f = open(path, "a+")
    try:
        if fcntl is not None:
            try:
                fcntl.flock(f.fileno(), fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
            except BlockingIOError:
                yield False
                return
        yield True
    finally:
        if fcntl is not None:
            try:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
        f.close()


def _safe(name: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in name)[:80]


# start -------------------------------------------------------------------------------------

def start_self(agent, task: str, *, job_dir: str | Path | None = None, jobs_root: str | Path | None = None,
               context=(), grant=(), capabilities=(), skills=(), output=None,
               limits: Limits | None = None, local_only: bool = False, host: str | None = None,
               view: str = "full") -> Exchange:
    """Start a self job and return the first request.

    ``grant`` names built-in capabilities (``"read_excerpt"`` reads the job's documents).
    ``capabilities`` takes Capability objects or ``"module:attr"`` import strings; Capability
    objects registered here must be passed again to :func:`advance_self` in a new process.
    """
    caps: list[Capability] = []
    sources: dict[str, dict] = {}
    docs_for_builtin = None
    for name in grant or ():
        if name not in BUILTINS:
            raise PreflightError(f"unknown built-in capability {name!r}; built-ins: {BUILTINS}")
    for item in capabilities or ():
        if isinstance(item, str):
            for c in _import_caps(item):
                caps.append(c)
                sources[c.name] = {"kind": "module", "ref": item}
        elif isinstance(item, Capability):
            caps.append(item)
            sources[item.name] = {"kind": "python"}
        else:
            raise PreflightError(f"capabilities must be Capability objects or 'module:attr' strings")
    if "read_excerpt" in (grant or ()):
        from .documents import normalise_context
        docs_for_builtin = normalise_context(context)
        caps.append(excerpt_reader(docs_for_builtin))
        sources["read_excerpt"] = {"kind": "builtin", "ref": "read_excerpt"}
    route_info = {"host": host or "unspecified", "approved_host": bool(local_only),
                  "locality": "keep within this host" if local_only else "unrestricted"}
    spec = prepare(agent, task, route="self", context=context, capabilities=caps, skills=skills,
                   output=output, limits=limits or SELF_LIMITS, local_only=local_only, route_info=route_info)
    if job_dir is None:
        job_dir = Path(jobs_root or Path.cwd() / "agentspell-jobs") / spec.run_id
    job_dir = Path(job_dir).resolve()
    if job_dir.exists() and any(job_dir.iterdir()):
        raise PreflightError(f"job directory {job_dir} is not empty")
    job_dir.mkdir(parents=True, exist_ok=True)
    _stage(job_dir, spec, sources)
    store = DirStore(job_dir)
    job = Job(spec, store, new_state(spec))
    job.state.update({"deliveries": {}, "issued_at_history": {}, "processing": None})
    job.emit("started", route="self", run_id=spec.run_id, host=route_info["host"])
    job.save()
    with _locked(job_dir):
        return _issue(job, view=view)


def _import_caps(ref: str) -> list[Capability]:
    mod, _, attr = ref.partition(":")
    if not mod or not attr:
        raise PreflightError(f"capability reference {ref!r} must be 'module:attr'")
    try:
        obj = getattr(importlib.import_module(mod), attr)
    except Exception as e:
        raise PreflightError(f"cannot import capability {ref!r}: {sanitise_error(e)}") from None
    if callable(obj) and not isinstance(obj, Capability):
        obj = obj()
    items = obj if isinstance(obj, (list, tuple)) else [obj]
    if not all(isinstance(c, Capability) for c in items):
        raise PreflightError(f"{ref!r} did not provide Capability objects")
    return list(items)


def _stage(job_dir: Path, spec: RunSpec, sources: dict) -> None:
    snap = job_dir / "snapshot"
    atomic_write(snap / "agent" / "AGENT.md", spec.agent.source_bytes)
    skills = []
    for i, sk in enumerate(spec.skills, 1):
        rel = f"snapshot/skills/{i:02d}-{sk.name}/SKILL.md"
        atomic_write(job_dir / rel, sk.source_bytes)
        skills.append({"file": rel, "label": sk.source_label, "sha256": sk.digest, "name": sk.name})
    docs = []
    for i, d in enumerate(spec.documents, 1):
        rel = f"snapshot/context/{i:02d}-{_safe(d.label)}.txt"
        atomic_write(job_dir / rel, d.text)
        docs.append({"file": rel, "label": d.label, "inline": d.inline, "sha256": d.digest})
    job = {
        "format": JOB_FORMAT, "run_id": spec.run_id, "created": now_iso(), "task": spec.task,
        "agent": {"file": "snapshot/agent/AGENT.md", "label": spec.agent.source_label, "sha256": spec.agent.digest,
                  "id": spec.agent.id, "revision": spec.agent.revision},
        "skills": skills, "documents": docs,
        "capabilities": [{"name": n, "scope": c.scope, **sources.get(n, {"kind": "python"})}
                         for n, c in spec.capabilities.items()],
        "withheld": spec.withheld, "output": spec.output, "limits": spec.limits.to_dict(),
        "local_only": spec.local_only, "route_info": spec.route_info,
    }
    write_json(job_dir / "job.json", job)


# reopen ------------------------------------------------------------------------------------

def _verified(job_dir: Path, rel: str, digest: str) -> bytes:
    data = (job_dir / rel).read_bytes()
    from ._util import sha256_bytes
    if sha256_bytes(data) != digest:
        raise PreflightError(f"snapshot {rel} does not match its recorded SHA-256; the job was modified")
    return data


def _placeholder(name: str, scope: str) -> Capability:
    def missing(**_):
        raise CapabilityError(f"capability {name!r} is not loaded in this process")
    return Capability(name, "(not loaded)", {"type": "object"}, missing, scope)


def _open(job_dir: Path, capabilities=None, *, need_callables: bool = True) -> Job:
    job_dir = Path(job_dir).resolve()
    if not (job_dir / "job.json").is_file():
        raise PreflightError(f"{job_dir} is not an agentSpell job directory (no job.json)")
    j = read_json(job_dir / "job.json")
    agent = Agent.from_bytes(_verified(job_dir, j["agent"]["file"], j["agent"]["sha256"]), label=j["agent"]["label"])
    skills = [WorkerSkill.from_bytes(_verified(job_dir, s["file"], s["sha256"]), label=s["label"]) for s in j["skills"]]
    docs = [Document(d["label"], _verified(job_dir, d["file"], d["sha256"]).decode("utf-8"), d["inline"])
            for d in j["documents"]]
    supplied = {c.name: c for c in (capabilities or ())}
    caps: dict[str, Capability] = {}
    for c in j["capabilities"]:
        name, kind = c["name"], c.get("kind")
        if kind == "builtin" and c.get("ref") == "read_excerpt":
            cap = excerpt_reader(docs, name=name)
        elif kind == "module":
            cap = next((x for x in _import_caps(c["ref"]) if x.name == name), None)
        else:
            cap = supplied.get(name)
        if cap is None:
            if need_callables:
                raise PreflightError(f"capability {name!r} was registered from Python; pass it again "
                                     "(advance_self(..., capabilities=[...])) to continue")
            cap = _placeholder(name, c["scope"])
        if cap.scope != c["scope"]:
            raise PreflightError(f"capability {name!r} scope changed from {c['scope']!r} to {cap.scope!r}")
        caps[name] = cap
    limits = dict(j["limits"])
    if "max_tool_calls" in limits and "max_tool_calls_per_turn" not in limits:
        limits["max_tool_calls_per_turn"] = limits["max_tool_calls"]
    spec = RunSpec(run_id=j["run_id"], route="self", agent=agent, skills=skills, task=j["task"],
                   documents=docs, capabilities=caps, withheld=j["withheld"], output=j["output"],
                   limits=Limits(**limits), local_only=j["local_only"], route_info=j["route_info"])
    store = DirStore(job_dir)
    return Job(spec, store, store.load_state())


# views -------------------------------------------------------------------------------------

def _reply_help(job: Job, turn_id: str) -> dict:
    rid = job.spec.run_id
    final = {"run_id": rid, "turn_id": turn_id, "type": "final", "text": "<your complete answer>"}
    if job.spec.output["type"] == "json":
        final = {"run_id": rid, "turn_id": turn_id, "type": "final", "value": "<JSON value matching output.schema>"}
    help_ = {
        "final_answer": final,
        "final_answer_from_file": {"run_id": rid, "turn_id": turn_id, "type": "final",
                                   "text_file": "answer-" + turn_id + ".md"},
        "notes": [
            "Submit exactly one JSON reply for this turn_id, from the job directory: "
            "`agentspell advance --reply reply.json` (or pipe it: `agentspell advance --reply -`).",
            "text_file is a path inside the job directory; use it for long answers instead of escaping them in JSON.",
            "Answer as the agent described in `instructions`, using only the evidence in `messages` "
            "and results returned by agentSpell tools. Do not use your own tools for this task's evidence.",
        ],
    }
    if job.spec.capabilities:
        help_["tool_calls"] = {"run_id": rid, "turn_id": turn_id, "type": "tool_calls",
                               "calls": [{"name": next(iter(job.spec.capabilities)), "arguments": {}}]}
        help_["notes"].append("Tool calls run in the order given; each gets one result in the next request. "
                              "Do not invent call IDs: agentSpell assigns them.")
    return help_


def _content_items(msgs: list[dict]):
    for m in msgs:
        if isinstance(m.get("content"), str):
            yield m, "content"
        if isinstance(m.get("text"), str):
            yield m, "text"


def _shrink(job_dir: Path, turn_id: str, msgs: list[dict]) -> list[dict]:
    """Move large message bodies to files so a printed view stays readable."""
    msgs = json.loads(json.dumps(msgs))
    items = sorted(_content_items(msgs), key=lambda mk: -len(mk[0][mk[1]]))
    total = sum(len(m[k]) for m, k in items)
    n = 0
    for m, k in items:
        body = m[k]
        if len(body) <= ITEM_INLINE_LIMIT and total <= VIEW_BUDGET:
            continue
        n += 1
        rel = f"requests/{turn_id}/part-{n:02d}.txt"
        atomic_write(job_dir / rel, body)
        m[k] = None
        m[k + "_file"] = str((job_dir / rel).resolve())
        m[k + "_chars"] = len(body)
        total -= len(body)
    return msgs


def _view(job: Job, turn_id: str, view: str) -> dict:
    job_dir = job.store.job_dir
    full = read_json(job_dir / "requests" / f"{turn_id}.json")
    base = {
        "format": REQUEST_FORMAT, "run_id": job.spec.run_id, "turn_id": turn_id, "view": view,
        "job_dir": str(job_dir), "full_request_file": str((job_dir / "requests" / f"{turn_id}.json").resolve()),
        "act_as": "Answer this turn yourself as the worker agent defined in instructions. Do not call another model.",
    }
    if view == "full":
        base["task"] = job.spec.task
        base["instructions"] = full["instructions"]
        base["messages"] = _shrink(job_dir, turn_id, full["messages"])
        base["tools"] = full["tools"]
    else:
        prev, cur = job.state["issued_at_history"][turn_id]
        new = full["messages"][1 + prev:1 + cur]
        base["new_messages"] = _shrink(job_dir, turn_id, new)
        base["tools"] = [t["name"] for t in full["tools"]]
        base["note"] = ("Compact view: only messages added since your previous turn. If you lost the "
                        "conversation, run `agentspell show` for the full request before answering.")
    base["output"] = full["output"]
    base["remaining"] = full["remaining"]
    base["reply"] = _reply_help(job, turn_id)
    return base


def _issue(job: Job, *, view: str) -> Exchange:
    st = job.state
    turn_id = job.begin_turn()
    if turn_id is None:
        return _terminal(job)
    req = job.logical_request(turn_id)
    write_json(job.store.job_dir / "requests" / f"{turn_id}.json", req)
    st["issued_at_history"][turn_id] = [st.get("last_issue_len", 0), len(st["history"])]
    st["last_issue_len"] = len(st["history"])
    st["pending_turn"] = turn_id
    st["status"] = "waiting"
    st["deliveries"].setdefault(turn_id, []).append(view)
    job.save()
    job.emit("request_issued", turn=turn_id, view=view)
    return Exchange(job.spec.run_id, "pending", request=_view(job, turn_id, view), job_dir=str(job.store.job_dir))


def _terminal(job: Job, notice: str | None = None) -> Exchange:
    res = job.result()
    write_json(job.store.job_dir / "result.json", res.to_dict())
    return Exchange(job.spec.run_id, res.status, result=res, notice=notice, job_dir=str(job.store.job_dir))


def _outstanding(job: Job, view: str, notice: str | None = None) -> Exchange:
    st = job.state
    if job.terminal:
        return _terminal(job, notice)
    tid = st.get("pending_turn")
    if tid is None:
        return Exchange(job.spec.run_id, st["status"], notice=notice or "no pending request", job_dir=str(job.store.job_dir))
    st["deliveries"].setdefault(tid, []).append(view)
    job.save()
    job.emit("request_redelivered", turn=tid, view=view)
    return Exchange(job.spec.run_id, "pending", request=_view(job, tid, view), notice=notice,
                    job_dir=str(job.store.job_dir))


# advance -----------------------------------------------------------------------------------

_FINAL_KEYS = {"run_id", "turn_id", "type", "text", "text_file", "value"}
_TOOL_KEYS = {"run_id", "turn_id", "type", "calls", "text"}


def _to_reply(job: Job, turn_id: str, env: dict) -> Reply:
    t = env.get("type")
    if t == "final":
        extra = set(env) - _FINAL_KEYS
        given = [k for k in ("text", "text_file", "value") if k in env]
        if extra:
            return Reply("invalid", reason=f"unknown reply keys {sorted(extra)}")
        if len(given) != 1:
            return Reply("invalid", reason="a final reply needs exactly one of text, text_file or value")
        if "value" in env:
            if job.spec.output["type"] != "json":
                return Reply("invalid", reason="value is only for a JSON output contract; use text")
            return Reply("final", value=env["value"], has_value=True)
        if "text_file" in env:
            p = (job.store.job_dir / str(env["text_file"])).resolve()
            if job.store.job_dir.resolve() not in p.parents or not p.is_file():
                return Reply("invalid", reason="text_file must name an existing file inside the job directory")
            return Reply("final", text=p.read_text(encoding="utf-8", errors="replace"))
        if not isinstance(env["text"], str):
            return Reply("invalid", reason="text must be a string")
        return Reply("final", text=env["text"])
    if t == "tool_calls":
        extra = set(env) - _TOOL_KEYS
        calls = env.get("calls")
        if extra:
            return Reply("invalid", reason=f"unknown reply keys {sorted(extra)}")
        if not isinstance(calls, list) or not calls:
            return Reply("invalid", reason="calls must be a non-empty list")
        out = []
        for i, c in enumerate(calls, 1):
            if not isinstance(c, dict) or not isinstance(c.get("name"), str) or set(c) - {"name", "arguments"}:
                return Reply("invalid", reason=f"call {i} must be an object with name and arguments only")
            args = c.get("arguments", {})
            out.append(Call(f"{turn_id}.c{i}", c["name"], args if isinstance(args, dict) else None,
                            None if isinstance(args, dict) else "arguments must be a JSON object"))
        text = env.get("text") if isinstance(env.get("text"), str) else None
        return Reply("tool_calls", text=text, calls=out)
    return Reply("invalid", reason="type must be 'final' or 'tool_calls'")


def _process(job: Job, turn_id: str, env: dict) -> None:
    st = job.state
    already = job.terminal or any(e.get("kind") == "feedback" and e.get("turn") == turn_id for e in st["history"])
    if not already:
        job.apply_reply(turn_id, _to_reply(job, turn_id, env))
    st["processing"] = None
    job.save()


def _recover(job: Job) -> str | None:
    tid = job.state.get("processing")
    if not tid:
        return None
    env = read_json(job.store.job_dir / "replies" / f"{tid}.json")
    job.emit("recovered", turn=tid)
    _process(job, tid, env)
    return tid


def _parse(reply: Any) -> tuple[dict, bytes]:
    if isinstance(reply, dict):
        raw = json.dumps(reply, ensure_ascii=False).encode("utf-8")
        return reply, raw
    raw = reply.encode("utf-8") if isinstance(reply, str) else bytes(reply)
    try:
        env = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise SubmissionError("unreadable", f"reply is not valid JSON: {e}") from None
    if not isinstance(env, dict) or not isinstance(env.get("run_id"), str) or not isinstance(env.get("turn_id"), str):
        raise SubmissionError("unreadable", "reply must be a JSON object with string run_id and turn_id")
    return env, raw


def advance_self(job_dir: str | Path, reply: Any, *, capabilities=None, view: str = "compact") -> Exchange:
    """Submit one reply for the pending turn and return the next request or the result.

    Raises :class:`SubmissionError` (nothing consumed, nothing executed) for unreadable,
    wrong-run, stale or late replies. A duplicate of an accepted reply executes nothing and
    returns the current outstanding request or result with a notice.
    """
    job_dir = Path(job_dir).resolve()
    env, raw = _parse(reply)
    with _locked(job_dir):
        job = _open(job_dir, capabilities)
        _recover(job)
        st = job.state
        if env["run_id"] != job.spec.run_id:
            raise SubmissionError("wrong_run", f"reply is for run {env['run_id']!r}, this job is {job.spec.run_id!r}",
                                  pending_turn=st.get("pending_turn"))
        tid = env["turn_id"]
        if tid in st["consumed_turns"]:
            job.emit("duplicate_reply", turn=tid)
            return _outstanding(job, view, notice=f"duplicate: a reply for {tid} was already accepted; nothing was executed again")
        if job.terminal:
            job.emit("late_reply", turn=tid)
            raise SubmissionError("late", f"run already ended ({st['status']}); reply not executed")
        if tid != st.get("pending_turn"):
            raise SubmissionError("stale", f"turn {tid!r} is not pending (pending: {st.get('pending_turn')!r})",
                                  pending_turn=st.get("pending_turn"))
        if job.stop_requested():
            job.finish("cancelled", kind="stopped", message="Stop requested; the reply was not executed")
            _terminal(job)
            raise SubmissionError("late", "Stop was requested; reply not executed")
        if not exclusive_create(job_dir / "replies" / f"{tid}.json", raw):
            return _outstanding(job, view, notice=f"duplicate: a reply for {tid} was already claimed")
        st["consumed_turns"].append(tid)
        st["pending_turn"] = None
        st["processing"] = tid
        st["status"] = "running"
        job.save()
        job.emit("reply_claimed", turn=tid)
        _process(job, tid, env)
        if job.terminal:
            return _terminal(job)
        return _issue(job, view=view)


def show_self(job_dir: str | Path, *, view: str = "full", capabilities=None) -> Exchange:
    """Return the outstanding request (full view by default) or the terminal result.
    Finishes processing a claimed reply interrupted by a crash, when its callables are loadable."""
    job_dir = Path(job_dir).resolve()
    with _locked(job_dir):
        job = _open(job_dir, capabilities, need_callables=False)
        if job.state.get("processing"):
            job = _open(job_dir, capabilities, need_callables=True)
            _recover(job)
            if not job.terminal:
                return _issue(job, view=view)
        return _outstanding(job, view)


def stop_self(job_dir: str | Path) -> Exchange:
    """Request Stop. No further tool dispatch or model turn happens after this returns; a
    callable already running in another process may finish and is reported as such."""
    job_dir = Path(job_dir).resolve()
    if not (job_dir / "job.json").is_file():
        raise PreflightError(f"{job_dir} is not an agentSpell job directory")
    atomic_write(job_dir / "STOP", now_iso() + "\n")
    with _locked(job_dir, blocking=False) as got:
        job = _open(job_dir, None, need_callables=False)
        if not got:
            job.emit("stop_requested", busy=True)
            return Exchange(job.spec.run_id, job.state["status"], job_dir=str(job_dir),
                            notice="Stop recorded; the running advance stops before its next dispatch")
        job.emit("stop_requested", busy=False)
        if not job.terminal and not job.state.get("processing"):
            job.finish("cancelled", kind="stopped", message="Stop requested by the owner or host")
        return _terminal(job) if job.terminal else Exchange(job.spec.run_id, job.state["status"], job_dir=str(job_dir),
                                                            notice="Stop recorded")


def result_self(job_dir: str | Path) -> RunResult | None:
    p = Path(job_dir) / "result.json"
    if p.is_file():
        return RunResult.from_dict(read_json(p))
    return None


def progress_self(job_dir: str | Path) -> dict:
    """Read persisted progress without delivering a request or loading capabilities."""
    job_dir = Path(job_dir).resolve()
    st = read_json(job_dir / "state.json")
    return {"run_id": read_json(job_dir / "job.json")["run_id"], "status": st["status"],
            "pending_turn": st.get("pending_turn"), "job_dir": str(job_dir),
            "counters": {k: st[k] for k in ("turns", "tool_calls", "repairs")},
            "outputs": st["outputs"]}


def peek_self(job_dir: str | Path) -> dict:
    """Read-only snapshot for observers (the workbench): status, pending turn, the logical
    request and the result. Records no delivery and takes no lock."""
    job_dir = Path(job_dir).resolve()
    j = read_json(job_dir / "job.json")
    st = read_json(job_dir / "state.json")
    out = {"run_id": j["run_id"], "status": st["status"], "pending_turn": st.get("pending_turn"),
           "counters": {"turns": st["turns"], "tool_calls": st["tool_calls"], "repairs": st["repairs"]},
           "deliveries": st.get("deliveries", {}), "job_dir": str(job_dir)}
    tid = st.get("pending_turn")
    if tid and (job_dir / "requests" / f"{tid}.json").is_file():
        out["request"] = read_json(job_dir / "requests" / f"{tid}.json")
        rid = j["run_id"]
        out["reply_examples"] = {
            "final": {"run_id": rid, "turn_id": tid, "type": "final", "text": "..."},
            "tool_calls": {"run_id": rid, "turn_id": tid, "type": "tool_calls",
                           "calls": [{"name": "read_excerpt", "arguments": {"source": "...", "query": "..."}}]},
        }
    res = result_self(job_dir)
    if res is not None:
        out["result"] = res.to_dict()
    return out
