"""The shared runner: one bounded loop, used identically by the API route and the self route.

A route produces a :class:`Reply` for each model turn. The engine validates it, dispatches
admitted tool calls, applies limits and Stop, and decides whether the job continues.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from ._util import now_iso, sanitise_error
from .agent import Agent
from .capabilities import Capability, ToolResult, render_output
from .documents import Document
from .errors import CapabilityError, PreflightError
from .result import TERMINAL, RunResult
from .schema import validate
from .skills import WorkerSkill
from .store import MemoryStore


@dataclass(frozen=True)
class Limits:
    """Run bounds. Repairs count as model turns; each reply has its own tool-call cap."""

    max_turns: int = 12
    max_tool_calls_per_turn: int = 20
    max_repairs: int = 2
    max_seconds: float = 1800.0
    max_tool_result_chars: int = 8000
    # Preserve the original cumulative budget when reopening an older self job.
    max_tool_calls: int | None = None

    def __post_init__(self) -> None:
        for k in ("max_turns", "max_tool_calls_per_turn", "max_tool_result_chars") + (
            ("max_tool_calls",) if self.max_tool_calls is not None else ()
        ):
            v = getattr(self, k)
            if isinstance(v, bool) or not isinstance(v, int) or v < 1:
                raise PreflightError(f"limits.{k} must be a positive integer")
        if isinstance(self.max_repairs, bool) or not isinstance(self.max_repairs, int) or self.max_repairs < 0:
            raise PreflightError("limits.max_repairs must be a non-negative integer")
        if isinstance(self.max_seconds, bool) or not isinstance(self.max_seconds, (int, float)) or not self.max_seconds > 0:
            raise PreflightError("limits.max_seconds must be positive")

    def to_dict(self) -> dict:
        out = {k: getattr(self, k) for k in ("max_turns", "max_tool_calls_per_turn", "max_repairs",
                                             "max_seconds", "max_tool_result_chars")}
        if self.max_tool_calls is not None:
            out["max_tool_calls"] = self.max_tool_calls
        return out


@dataclass
class Call:
    id: str
    name: str
    arguments: Any = None          # parsed object, or None when unparseable
    arguments_error: str | None = None


@dataclass
class Reply:
    """A normalised model turn. ``kind`` is ``final``, ``tool_calls`` or ``invalid``
    (truncated, unclean or malformed: nothing is dispatched)."""

    kind: str
    text: str | None = None
    value: Any = None
    has_value: bool = False
    calls: list[Call] = field(default_factory=list)
    reason: str | None = None
    usage: dict | None = None
    cost: float | None = None
    append_assistant: bool = True  # False: the turn cannot be replayed (unclean API turn)


@dataclass
class RunSpec:
    run_id: str
    route: str
    agent: Agent
    skills: list[WorkerSkill]
    task: str
    documents: list[Document]
    capabilities: dict[str, Capability]   # eligible and admitted, in offer order
    withheld: list[dict]
    output: dict
    limits: Limits
    local_only: bool
    route_info: dict

    # Prompt assembly, in stable order: agent, ordered skills, rules | evidence, task.
    def instructions(self) -> str:
        parts = ["You are acting as the agent defined below. Work only on the assigned task.", "",
                 self.agent.instructions]
        for i, sk in enumerate(self.skills, 1):
            parts += ["", f"## Selected procedure {i}: {sk.name}", "", sk.procedure]
        parts += ["", "## Rules of this run", ""]
        if self.capabilities:
            parts.append("- Tools: you may call only these tools: " + ", ".join(self.capabilities) + ".")
        else:
            parts.append("- Tools: none are available in this run. Answer from the assigned evidence.")
        if self.output["type"] == "json":
            parts.append("- Output: your final answer must be a single JSON value matching this schema: "
                         + json.dumps(self.output.get("schema", {}), sort_keys=True))
        else:
            parts.append("- Output: your final answer is plain text (Markdown allowed).")
        parts.append("- If two instructions cannot both be followed, identify the conflicting "
                     "instructions in your answer and explain what you did.")
        return "\n".join(parts)

    def first_user_message(self) -> str:
        parts = []
        inline = [d for d in self.documents if d.inline]
        listed = [d for d in self.documents if not d.inline]
        if inline or listed:
            parts.append("# Assigned evidence")
            for i, d in enumerate(inline, 1):
                parts += ["", f"## Document {i}: {d.label} ({len(d.text)} characters)", "", d.text]
            if listed:
                parts += ["", "## Documents available through tools only (not shown here)"]
                parts += [f"- {d.label} ({len(d.text)} characters)" for d in listed]
            parts.append("")
        parts += ["# Task", "", self.task]
        return "\n".join(parts)

    def tool_definitions(self) -> list[dict]:
        return [c.definition() for c in self.capabilities.values()]

    def summary(self) -> dict:
        return {
            "run_id": self.run_id, "route": self.route, "task": self.task,
            "agent": self.agent.summary(),
            "skills": [s.summary() for s in self.skills],
            "documents": [{"label": d.label, "inline": d.inline, "chars": len(d.text),
                           "sha256": d.digest} for d in self.documents],
            "capabilities": [{"name": c.name, "scope": c.scope} for c in self.capabilities.values()],
            "withheld": self.withheld, "output": self.output, "limits": self.limits.to_dict(),
            "local_only": self.local_only, "route_info": self.route_info,
        }


def new_state(spec: RunSpec, clock: Callable[[], float] = time.time) -> dict:
    t = clock()
    return {
        "status": "running", "started_at": t, "deadline": t + spec.limits.max_seconds,
        "turns": 0, "tool_calls": 0, "repairs": 0,
        "history": [], "outputs": [], "pending_turn": None, "consumed_turns": [],
        "usage": {"turns_reported": 0, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
        "cost": {"turns_reported": 0, "total": 0.0},
        "text": None, "value": None, "partial": False, "error": None,
        "stop_noted": False, "in_flight_after_stop": [],
    }


class Job:
    """Engine over a spec, a mutable state dict and a store."""

    def __init__(self, spec: RunSpec, store: MemoryStore | None = None, state: dict | None = None,
                 *, stop_check: Callable[[], bool] | None = None,
                 clock: Callable[[], float] = time.time,
                 on_event: Callable[[dict], None] | None = None):
        self.spec = spec
        self.store = store or MemoryStore()
        self.state = state if state is not None else new_state(spec, clock)
        self.clock = clock
        self._stop_check = stop_check
        self._on_event = on_event

    # infrastructure ---------------------------------------------------------------------
    def emit(self, type_: str, **data) -> None:
        ev = {"t": now_iso(), "type": type_, **data}
        self.store.event(ev)
        if self._on_event:
            try:
                self._on_event(ev)
            except Exception:
                pass

    def save(self) -> None:
        self.store.save_state(self.state)

    def stop_requested(self) -> bool:
        return bool((self._stop_check and self._stop_check()) or self.store.stop_requested())

    def deadline_passed(self) -> bool:
        return self.clock() >= self.state["deadline"]

    @property
    def terminal(self) -> bool:
        return self.state["status"] in TERMINAL

    def finish(self, status: str, *, kind: str | None = None, message: str | None = None,
               text: str | None = None, value: Any = None, has_value: bool = False, **extra) -> None:
        assert status in TERMINAL
        st = self.state
        st["status"] = status
        st["pending_turn"] = None
        if status == "succeeded":
            st["text"], st["partial"] = text, False
            if has_value:
                st["value"] = value
        else:
            st["error"] = {"kind": kind or status, "message": message or status, **extra}
            last = self._last_assistant_text()
            if last and st["text"] is None:
                st["text"], st["partial"] = last, True
        self.emit("finished", status=status, error=st["error"])
        self.save()

    def _last_assistant_text(self) -> str | None:
        for e in reversed(self.state["history"]):
            if e["role"] == "assistant" and (e.get("text") or "").strip():
                return e["text"]
        return self.state.get("last_invalid_text")

    # turn lifecycle ---------------------------------------------------------------------
    def begin_turn(self) -> str | None:
        """Check Stop, deadline and the turn budget before requesting a model turn.
        Returns the new turn ID, or None if the job ended."""
        if self.terminal:
            return None
        if self.stop_requested():
            self.finish("cancelled", kind="stopped", message="Stop requested; no further model turns")
            return None
        if self.deadline_passed():
            self.finish("timed_out", kind="deadline", message=f"run deadline of {self.spec.limits.max_seconds}s passed")
            return None
        if self.state["turns"] >= self.spec.limits.max_turns:
            self.finish("limit_exhausted", kind="max_turns",
                        message=f"turn limit {self.spec.limits.max_turns} reached without a final answer")
            return None
        turn_id = f"t{self.state['turns'] + 1}"
        self.emit("turn_started", turn=turn_id)
        return turn_id

    def logical_request(self, turn_id: str) -> dict:
        lim = self.spec.limits
        st = self.state
        return {
            "run_id": self.spec.run_id,
            "turn_id": turn_id,
            "instructions": self.spec.instructions(),
            "messages": [{"role": "user", "content": self.spec.first_user_message()}]
                        + [self._message_view(e) for e in st["history"]],
            "tools": self.spec.tool_definitions(),
            "output": self.spec.output,
            "remaining": {
                "turns": lim.max_turns - st["turns"],
                "tool_calls_per_turn": lim.max_tool_calls_per_turn,
                **({"tool_calls": lim.max_tool_calls - st["tool_calls"]}
                   if lim.max_tool_calls is not None else {}),
                "repairs": lim.max_repairs - st["repairs"],
                "seconds": max(0, int(st["deadline"] - self.clock())),
            },
        }

    @staticmethod
    def _message_view(e: dict) -> dict:
        if e["role"] == "assistant":
            out = {"role": "assistant", "text": e.get("text")}
            if e.get("calls"):
                out["calls"] = [{"id": c["id"], "name": c["name"], "arguments": c.get("arguments")}
                                for c in e["calls"]]
            return out
        if e["role"] == "tool":
            return {"role": "tool", "call_id": e["call_id"], "name": e["name"], "content": e["content"]}
        return {"role": "user", "content": e["content"]}

    def _account(self, reply: Reply) -> None:
        st = self.state
        if reply.usage is not None:
            u = st["usage"]
            u["turns_reported"] += 1
            for k in ("input_tokens", "output_tokens", "total_tokens"):
                v = reply.usage.get(k)
                if v is None or u.get(k) is None:
                    u[k] = None
                else:
                    u[k] += v
        if reply.cost is not None:
            st["cost"]["turns_reported"] += 1
            st["cost"]["total"] += reply.cost

    def apply_reply(self, turn_id: str, reply: Reply) -> bool:
        """Apply one model turn. Returns True if the job continues to another turn."""
        st = self.state
        if self.terminal:
            return False
        if turn_id not in st.setdefault("counted_turns", []):
            st["turns"] += 1
            st["counted_turns"].append(turn_id)
            self._account(reply)
        self.emit("reply", turn=turn_id, kind=reply.kind, calls=len(reply.calls), reason=reply.reason)
        if reply.kind == "invalid":
            if (reply.text or "").strip():
                st["last_invalid_text"] = reply.text
            return self._repair(turn_id, reply.reason or "reply could not be accepted", None)
        if reply.kind == "tool_calls":
            ids = [c.id for c in reply.calls]
            if not reply.calls or len(set(ids)) != len(ids):
                return self._repair(turn_id, "tool call envelope is malformed (no calls or duplicate call IDs); "
                                    "no calls were executed", None)
            return self._run_batch(turn_id, reply)
        if reply.kind == "final":
            return self._accept_final(turn_id, reply)
        return self._repair(turn_id, f"unknown reply kind {reply.kind!r}", None)

    def _assistant_entry(self, turn_id: str, reply: Reply) -> dict:
        return {"role": "assistant", "turn": turn_id, "text": reply.text,
                "calls": [{"id": c.id, "name": c.name, "arguments": c.arguments,
                           "arguments_error": c.arguments_error} for c in reply.calls]}

    def _repair(self, turn_id: str, reason: str, entry: dict | None) -> bool:
        st = self.state
        st["repairs"] += 1
        self.emit("repair", turn=turn_id, reason=reason, repairs=st["repairs"])
        if st["repairs"] > self.spec.limits.max_repairs:
            self.finish("failed", kind="invalid_reply",
                        message=f"repair limit {self.spec.limits.max_repairs} exceeded; last problem: {reason}")
            return False
        if entry is not None and not any(e.get("turn") == turn_id for e in st["history"]):
            st["history"].append(entry)
        st["history"].append({"role": "user", "kind": "feedback", "turn": turn_id,
                              "content": f"Your previous reply could not be accepted: {reason}. "
                                         "Reply again following the reply contract."})
        self.save()
        return True

    def _accept_final(self, turn_id: str, reply: Reply) -> bool:
        out = self.spec.output
        entry = self._assistant_entry(turn_id, reply) if reply.append_assistant else None
        if out["type"] == "text":
            if not isinstance(reply.text, str) or not reply.text.strip():
                return self._repair(turn_id, "the final answer is empty", entry)
            if entry:
                self.state["history"].append(entry)
            self.finish("succeeded", text=reply.text)
            return False
        # JSON contract
        if reply.has_value:
            value = reply.value
            text = reply.text if reply.text is not None else json.dumps(value, ensure_ascii=False)
        else:
            text = (reply.text or "").strip()
            if text.startswith("```"):
                text = text.strip("`")
                text = text[4:] if text.startswith("json") else text
            try:
                value = json.loads(text)
            except json.JSONDecodeError as e:
                return self._repair(turn_id, f"the final answer is not valid JSON ({e.msg} at position {e.pos})", entry)
        problems = validate(value, out.get("schema", {}))
        if problems:
            return self._repair(turn_id, "the final answer does not match the output schema: "
                                + "; ".join(problems[:5]), entry)
        if entry:
            self.state["history"].append(entry)
        self.finish("succeeded", text=text, value=value, has_value=True)
        return False

    # tool batches -----------------------------------------------------------------------
    def _run_batch(self, turn_id: str, reply: Reply) -> bool:
        st, lim = self.state, self.spec.limits
        calls = reply.calls
        if not any(e.get("turn") == turn_id and e["role"] == "assistant" for e in st["history"]):
            cap = lim.max_tool_calls_per_turn
            legacy = lim.max_tool_calls
            allowance = cap if legacy is None else min(cap, legacy - st["tool_calls"])
            if len(calls) > allowance:
                kind = "max_tool_calls_per_turn" if len(calls) > cap else "max_tool_calls"
                st["history"].append(self._assistant_entry(turn_id, reply))
                for c in calls:
                    self._record(turn_id, c, "undispatched", "not dispatched: batch exceeds the remaining call allowance")
                self.finish("limit_exhausted", kind=kind,
                            message=f"batch of {len(calls)} calls exceeds this turn's allowance of {allowance}; "
                                    "none were dispatched")
                return False
            st["history"].append(self._assistant_entry(turn_id, reply))
            self.save()
        done_ids = {e["call_id"] for e in st["history"] if e["role"] == "tool"}
        for idx, call in enumerate(calls):
            if call.id in done_ids:
                continue
            prior = self.store.get_done(call.id)
            if prior is not None:  # resumed after a crash between done-record and state save
                self._append_result(call, prior["content"])
                continue
            if self.store.get_intent(call.id) is not None:
                self._uncertain(turn_id, calls, idx, "dispatch intent recorded but no outcome: the process "
                                "stopped while the call was running; outcome unknown and not replayed")
                return False
            if self.stop_requested():
                self._undispatch(turn_id, calls[idx:], "not dispatched: Stop requested")
                self.finish("cancelled", kind="stopped", message="Stop requested before dispatch")
                return False
            if self.deadline_passed():
                self._undispatch(turn_id, calls[idx:], "not dispatched: run deadline passed")
                self.finish("timed_out", kind="deadline", message="run deadline passed before dispatch")
                return False
            st["tool_calls"] += 1
            self.save()
            cont = self._dispatch(turn_id, call, calls, idx)
            if not cont:
                return False
        if self.stop_requested():
            self.finish("cancelled", kind="stopped", message="Stop requested; no further model turns")
            return False
        return True

    def _append_result(self, call: Call, content: str) -> None:
        self.state["history"].append({"role": "tool", "call_id": call.id, "name": call.name, "content": content})

    def _record(self, turn_id: str, call: Call, status: str, content: str, **extra) -> dict:
        rec = {"id": call.id, "turn": turn_id, "name": call.name, "arguments": call.arguments,
               "status": status, "content": content, **extra}
        self.state["outputs"].append(rec)
        return rec

    def _undispatch(self, turn_id: str, calls: list[Call], why: str) -> None:
        for c in calls:
            self._record(turn_id, c, "undispatched", why)

    def _uncertain(self, turn_id: str, calls: list[Call], idx: int, why: str) -> None:
        call = calls[idx]
        self._record(turn_id, call, "uncertain", why)
        self._undispatch(turn_id, calls[idx + 1:], "not dispatched: an earlier call in the batch has an uncertain outcome")
        self.finish("failed", kind="uncertain_outcome", message=why, call_id=call.id)

    def _cap_content(self, text: str) -> tuple[str, dict]:
        limit = self.spec.limits.max_tool_result_chars
        n = len(text)
        if n > limit:
            out = text[:limit] + f"\n[agentspell: output truncated from {n} to {limit} characters]"
            return out, {"original_chars": n, "delivered_chars": limit, "truncated": True}
        return text, {"original_chars": n, "delivered_chars": n, "truncated": False}

    def _deliver(self, turn_id: str, call: Call, status: str, content: str, **extra) -> None:
        if not content.strip():
            content = "(empty result)"
        content, sizes = self._cap_content(content)
        rec = self._record(turn_id, call, status, content, **sizes, **extra)
        self.store.write_done(call.id, {"status": status, "content": content})
        self._append_result(call, content)
        self.emit("tool_result", turn=turn_id, call_id=call.id, name=call.name, status=status,
                  chars=sizes["delivered_chars"], truncated=sizes["truncated"])
        self.save()
        return rec

    def _dispatch(self, turn_id: str, call: Call, calls: list[Call], idx: int) -> bool:
        cap = self.spec.capabilities.get(call.name)
        if cap is None:
            self._deliver(turn_id, call, "denied",
                          f"Error: tool {call.name!r} is not available in this run. "
                          f"Available: {', '.join(self.spec.capabilities) or 'none'}.")
            return True
        if call.arguments_error is not None or not isinstance(call.arguments, dict):
            why = call.arguments_error or "arguments must be a JSON object"
            self._deliver(turn_id, call, "invalid_arguments", f"Error: invalid arguments for {call.name}: {why}")
            return True
        problems = validate(call.arguments, cap.parameters)
        if problems:
            self._deliver(turn_id, call, "invalid_arguments",
                          f"Error: invalid arguments for {call.name}: " + "; ".join(problems[:5]))
            return True
        self.store.write_intent(call.id, {"turn": turn_id, "name": call.name, "t": now_iso()})
        self.emit("dispatch", turn=turn_id, call_id=call.id, name=call.name)
        try:
            out = cap.func(**call.arguments)
        except CapabilityError as e:
            self._deliver(turn_id, call, "error", "Error: " + sanitise_error(str(e) or "capability error"))
            return True
        except KeyboardInterrupt:
            self._uncertain(turn_id, calls, idx, "interrupted while the call was running; outcome unknown and not replayed")
            self.state["status"] = "interrupted"
            self.save()
            raise
        except BaseException as e:  # noqa: BLE001 - anything else after invocation is uncertain
            self._uncertain(turn_id, calls, idx, "the capability raised after invocation ("
                            + sanitise_error(e) + "); outcome unknown and not replayed")
            return False
        extra: dict = {}
        try:
            content = render_output(out)
            if isinstance(out, ToolResult) and out.meta:
                extra["meta"] = json.loads(json.dumps(dict(out.meta), default=str))
        except Exception as e:  # unserialisable return: the call did run
            content = "Error: capability returned an unserialisable value: " + sanitise_error(e)
        if self.stop_requested():
            extra["completed_after_stop"] = True
        self._deliver(turn_id, call, "ok", content, **extra)
        return True

    # results ----------------------------------------------------------------------------
    def result(self) -> RunResult:
        st, spec = self.state, self.spec
        usage = None
        if st["turns"] and st["usage"]["turns_reported"] == st["turns"]:
            usage = {k: st["usage"][k] for k in ("input_tokens", "output_tokens", "total_tokens")}
        cost = st["cost"]["total"] if st["turns"] and st["cost"]["turns_reported"] == st["turns"] else None
        return RunResult(
            run_id=spec.run_id, status=st["status"], route=spec.route,
            text=st["text"], value=st["value"], partial=st["partial"], error=st["error"],
            outputs=list(st["outputs"]), usage=usage, cost=cost,
            counters={"turns": st["turns"], "tool_calls": st["tool_calls"], "repairs": st["repairs"],
                      "usage_turns_reported": st["usage"]["turns_reported"],
                      "cost_turns_reported": st["cost"]["turns_reported"]},
            agent=spec.agent.summary(), skills=[s.summary() for s in spec.skills],
            run=spec.summary(), events=self.store.all_events(),
            job_dir=str(self.store.job_dir) if self.store.job_dir else None,
        )
