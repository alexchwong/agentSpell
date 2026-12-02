"""Run results."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

TERMINAL = ("succeeded", "failed", "cancelled", "timed_out", "limit_exhausted", "interrupted")
STATUSES = TERMINAL + ("waiting",)
RESULT_FORMAT = "agentspell.result/1"


@dataclass
class RunResult:
    """Outcome of one run.

    ``status`` is one of ``succeeded``, ``failed``, ``cancelled``, ``timed_out``,
    ``limit_exhausted``, ``interrupted`` or (self route only) ``waiting``.
    ``text`` is the accepted final answer (or, when ``partial`` is true, unfinished assistant
    text). ``value`` is the parsed value for a JSON output contract. ``error`` is
    ``{"kind", "message"}`` or ``None``. ``outputs`` lists every tool call attempt.
    ``usage`` and ``cost`` are ``None`` unless every model turn reported them.
    """

    run_id: str
    status: str
    route: str
    text: str | None = None
    value: Any = None
    partial: bool = False
    error: dict | None = None
    outputs: list = field(default_factory=list)
    usage: dict | None = None
    cost: float | None = None
    counters: dict = field(default_factory=dict)
    agent: dict = field(default_factory=dict)
    skills: list = field(default_factory=list)
    run: dict = field(default_factory=dict)
    events: list = field(default_factory=list)
    job_dir: str | None = None
    pending: dict | None = None

    @property
    def ok(self) -> bool:
        return self.status == "succeeded"

    def to_dict(self, *, events: bool = True) -> dict:
        d = asdict(self)
        d["format"] = RESULT_FORMAT
        if not events:
            d.pop("events")
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "RunResult":
        d = dict(d)
        d.pop("format", None)
        return cls(**d)
