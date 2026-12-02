"""The modelSpell API route and the blocking ``run()`` entry point."""
from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping

import modelspell
from modelspell import (Cancelled, CancelHandle, Message, ModelSpellError, ToolDefinition,
                        ToolOutput)

from ._util import sanitise_error, write_json
from .engine import Call, Job, Limits, Reply, RunSpec
from .errors import PreflightError
from .prepare import prepare
from .result import RunResult
from .store import DirStore, MemoryStore

GENERATION = ("reasoning", "max_tokens", "temperature", "top_p", "top_k", "min_p",
              "repetition_penalty", "presence_penalty", "frequency_penalty", "seed", "stop",
              "provider")


@dataclass(frozen=True)
class ModelBinding:
    """A modelSpell endpoint, model and generation settings for one run.

    ``local=True`` is the caller's declaration that the endpoint is inside the approved local
    boundary; ``local_only`` runs refuse any binding without it (OpenRouter never qualifies).
    """

    endpoint: modelspell.Endpoint
    model: Any
    settings: Mapping[str, Any] = field(default_factory=dict)
    local: bool = False
    timeout: float = 900.0
    rate_limit_retries: int = 0
    max_retry_wait: float = 30.0

    def __post_init__(self) -> None:
        bad = set(self.settings) - set(GENERATION)
        if bad:
            raise PreflightError(f"unsupported model settings {sorted(bad)}; allowed: {list(GENERATION)}")
        object.__setattr__(self, "settings", dict(self.settings))

    @property
    def model_id(self) -> str:
        return self.model if isinstance(self.model, str) else getattr(self.model, "id", str(self.model))

    def summary(self) -> dict:
        return {"kind": self.endpoint.kind, "base_url": self.endpoint.base_url, "model": self.model_id,
                "settings": self.settings, "local": self.local, "timeout": self.timeout,
                "rate_limit_retries": self.rate_limit_retries}


def model(endpoint: modelspell.Endpoint, model_id, *, local: bool = False, timeout: float = 900.0,
          rate_limit_retries: int = 0, max_retry_wait: float = 30.0, **settings) -> ModelBinding:
    """Convenience constructor: ``model(Endpoint("openrouter"), "author/slug", provider={...})``."""
    return ModelBinding(endpoint, model_id, settings, local, timeout, rate_limit_retries, max_retry_wait)


class StopHandle:
    """Request Stop from any thread: no new dispatch, and the active API call is cancelled."""

    def __init__(self) -> None:
        self._flag = threading.Event()
        self._lock = threading.Lock()
        self._cancel: CancelHandle | None = None

    def stop(self) -> None:
        with self._lock:
            self._flag.set()
            c = self._cancel
        if c is not None:
            c.cancel()

    @property
    def stopped(self) -> bool:
        return self._flag.is_set()

    def _attach(self, c: CancelHandle | None) -> None:
        with self._lock:
            self._cancel = c
        if c is not None and self._flag.is_set():
            c.cancel()


class ApiAdapter:
    def __init__(self, binding: ModelBinding, spec: RunSpec):
        self.b = binding
        self.spec = spec
        self.tools = [ToolDefinition(c.name, c.description, c.parameters) for c in spec.capabilities.values()]
        self.native: dict[str, Any] = {}  # turn_id -> ToolTurn (replay data stays here)

    def _retry_kwargs(self) -> dict:
        return {"rate_limit_retries": self.b.rate_limit_retries, "max_retry_wait": self.b.max_retry_wait}

    def preflight(self) -> None:
        s = self.b.settings
        try:
            if self.tools:
                modelspell.check_tool_request(self.b.endpoint.kind, tools=self.tools, **s, **self._retry_kwargs())
            else:
                modelspell.check_completion(self.b.endpoint, self.b.model, **s, timeout=self.b.timeout,
                                            **self._retry_kwargs())
        except ModelSpellError as e:
            raise PreflightError(f"model settings refused by modelSpell: {sanitise_error(e)}") from None

    def _history(self, job: Job) -> list:
        out: list = [Message("system", self.spec.instructions()),
                     Message("user", self.spec.first_user_message())]
        for e in job.state["history"]:
            if e["role"] == "assistant":
                tt = self.native.get(e["turn"])
                out.append(tt if tt is not None else Message("assistant", e.get("text") or ""))
            elif e["role"] == "tool":
                out.append(ToolOutput(e["call_id"], e["content"]))
            else:
                out.append(Message("user", e["content"]))
        return out

    @staticmethod
    def _usage(result) -> tuple[dict | None, float | None]:
        u = result.usage
        usage = None if u is None else {"input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
                                        "total_tokens": u.total_tokens}
        return usage, result.cost

    def call(self, job: Job, turn_id: str, cancel: CancelHandle, max_retry_wait: float) -> Reply:
        s = self.b.settings
        kw = dict(timeout=self.b.timeout, cancel=cancel, rate_limit_retries=self.b.rate_limit_retries,
                  max_retry_wait=max(0.0, min(self.b.max_retry_wait, max_retry_wait)))
        msgs = self._history(job)
        if not self.tools:
            r = modelspell.complete(self.b.endpoint, self.b.model, msgs, **s, **kw)
            usage, cost = self._usage(r)
            if r.truncated:
                return Reply("invalid", text=r.text, reason=f"the reply was truncated (finish_reason={r.finish_reason})",
                             usage=usage, cost=cost, append_assistant=False)
            return Reply("final", text=r.text, usage=usage, cost=cost)
        tt = modelspell.complete_with_tools(self.b.endpoint, self.b.model, msgs, tools=self.tools, **s, **kw)
        usage, cost = self._usage(tt.result)
        if not tt.clean:
            return Reply("invalid", text=tt.result.text, usage=usage, cost=cost, append_assistant=False,
                         reason=f"the model turn did not finish cleanly (finish_reason={tt.result.finish_reason}, "
                                f"truncated={tt.result.truncated}); no tool was dispatched")
        if tt.tool_calls:
            ids = [c.id for c in tt.tool_calls]
            if len(set(ids)) != len(ids):
                return Reply("invalid", text=tt.result.text, usage=usage, cost=cost, append_assistant=False,
                             reason="duplicate tool call IDs; no tool was dispatched")
            calls = []
            for c in tt.tool_calls:
                try:
                    args, err = json.loads(c.arguments_json or "{}"), None
                except json.JSONDecodeError as e:
                    args, err = None, f"arguments are not valid JSON ({e.msg})"
                calls.append(Call(c.id, c.name, args, err))
            self.native[turn_id] = tt
            return Reply("tool_calls", text=tt.result.text, calls=calls, usage=usage, cost=cost)
        self.native[turn_id] = tt
        return Reply("final", text=tt.result.text, usage=usage, cost=cost)


def run(agent, task: str, *, model: ModelBinding | None = None, context=(), capabilities=(), skills=(),
        output=None, limits: Limits | None = None, local_only: bool = False, stop: StopHandle | None = None,
        job_dir: str | Path | None = None, on_event: Callable[[dict], None] | None = None) -> RunResult:
    """Run one agent on one assignment through modelSpell and block until it ends.

    Raises :class:`~agentspell.DefinitionError` or :class:`~agentspell.PreflightError` before any
    model turn when the definitions, selection, capabilities, locality or settings are invalid.
    Every other outcome is reported in the returned :class:`RunResult`.
    """
    if model is None:
        raise PreflightError("run() needs model=ModelBinding(...); for the self route use start_self()")
    if not isinstance(model, ModelBinding):
        raise PreflightError("model must be a ModelBinding (see agentspell.model())")
    if local_only:
        if not model.local or model.endpoint.kind == "openrouter":
            raise PreflightError("local_only=True refuses this model binding: it is not declared local "
                                 "(ModelBinding.local=True) or it is a remote service; nothing was sent")
    spec = prepare(agent, task, route="modelspell", context=context, capabilities=capabilities,
                   skills=skills, output=output, limits=limits, local_only=local_only,
                   route_info={"binding": model.summary()})
    adapter = ApiAdapter(model, spec)
    adapter.preflight()
    stop = stop or StopHandle()
    store: MemoryStore
    if job_dir is not None:
        store = DirStore(Path(job_dir))
        write_json(Path(job_dir) / "job.json", spec.summary())
        (Path(job_dir) / "instructions.txt").write_text(spec.instructions(), encoding="utf-8")
    else:
        store = MemoryStore()
    job = Job(spec, store, stop_check=lambda: stop.stopped, on_event=on_event)
    job.emit("started", **{"route": "modelspell", "run_id": spec.run_id})
    job.save()
    try:
        while True:
            turn_id = job.begin_turn()
            if turn_id is None:
                break
            cancel = CancelHandle()
            stop._attach(cancel)
            remaining = job.state["deadline"] - time.time()
            timer = threading.Timer(max(0.0, remaining), cancel.cancel)
            timer.daemon = True
            timer.start()
            try:
                reply = adapter.call(job, turn_id, cancel, remaining)
            except Cancelled:
                if stop.stopped:
                    job.finish("cancelled", kind="stopped", message="Stop requested; the active model call was cancelled")
                elif job.deadline_passed():
                    job.finish("timed_out", kind="deadline", message="run deadline reached during a model call")
                else:
                    job.finish("cancelled", kind="cancelled", message="model call cancelled")
                break
            except ModelSpellError as e:
                job.finish("failed", kind=f"provider:{type(e).__name__}", message=sanitise_error(e, 2000))
                break
            finally:
                timer.cancel()
                stop._attach(None)
            if not job.apply_reply(turn_id, reply):
                break
    except KeyboardInterrupt:
        if not job.terminal or job.state["status"] != "interrupted":
            job.state["status"] = "interrupted"
            job.state["error"] = job.state["error"] or {"kind": "interrupted", "message": "KeyboardInterrupt"}
            job.save()
        raise
    result = job.result()
    if job_dir is not None:
        write_json(Path(job_dir) / "result.json", result.to_dict())
    return result
