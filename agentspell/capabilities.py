"""Host capabilities: name, description, argument contract, callable and destination scope."""
from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

from ._util import NAME_RE
from .errors import CapabilityError, PreflightError
from .schema import check_schema

SCOPES = ("within", "external", "unknown")


@dataclass(frozen=True)
class Capability:
    """A callable the host registers for a run.

    ``func`` is called with the validated arguments as keyword arguments and may return a
    ``str`` or any JSON-serialisable value. ``scope`` is the caller's declaration of where the
    callable can send data: ``"within"`` the approved boundary, ``"external"``, or
    ``"unknown"`` (default). Agent and skill files can never set it.
    """

    name: str
    description: str
    parameters: Mapping[str, Any]
    func: Callable[..., Any] = field(compare=False, repr=False)
    scope: str = "unknown"

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not NAME_RE.match(self.name):
            raise PreflightError(f"capability name {self.name!r} must match {NAME_RE.pattern}")
        if not isinstance(self.description, str) or not self.description.strip():
            raise PreflightError(f"capability {self.name}: description is required")
        if self.scope not in SCOPES:
            raise PreflightError(f"capability {self.name}: scope must be one of {SCOPES}")
        if not callable(self.func):
            raise PreflightError(f"capability {self.name}: func is not callable")
        params = copy.deepcopy(dict(self.parameters))
        check_schema(params, where=f"capability {self.name} parameters")
        if params.get("type") != "object":
            raise PreflightError(f"capability {self.name}: parameters must be a schema of type 'object'")
        object.__setattr__(self, "parameters", params)

    def definition(self) -> dict:
        return {"name": self.name, "description": self.description,
                "parameters": copy.deepcopy(dict(self.parameters))}


def capability(name: str, description: str, parameters: Mapping[str, Any], *, scope: str = "unknown"):
    """Decorator form: ``@capability("lookup", "...", {...}, scope="within")``."""
    def wrap(func):
        return Capability(name, description, parameters, func, scope)
    return wrap


@dataclass(frozen=True)
class ToolResult:
    """Optional capability return value: ``content`` goes to the model as usual; ``meta`` (a
    JSON-serialisable dict) is recorded with the call in ``RunResult.outputs`` for the caller,
    e.g. ``{"matches": 0}`` so a harness can tell an empty search from a failed one."""

    content: Any
    meta: Mapping[str, Any] = field(default_factory=dict)


def render_output(value: Any) -> str:
    if isinstance(value, ToolResult):
        value = value.content
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


# Built-in read-only excerpt reader -------------------------------------------------------

EXCERPT_PARAMETERS = {
    "type": "object",
    "properties": {
        "source": {"type": "string", "description": "Document label exactly as listed in the assignment."},
        "query": {"type": "string", "minLength": 1,
                  "description": "Case-insensitive text to find; returns passages around up to 3 matches."},
        "offset": {"type": "integer", "minimum": 0,
                   "description": "Character offset to read from when no query is given (default 0)."},
        "length": {"type": "integer", "minimum": 1, "maximum": 4000,
                   "description": "Characters to return per passage (default 1500)."},
    },
    "required": ["source"],
    "additionalProperties": False,
}


def excerpt_reader(documents, *, name: str = "read_excerpt") -> Capability:
    """Read-only capability over caller-supplied documents (scope ``"within"``).

    ``documents`` is a sequence of :class:`~agentspell.Document` or a mapping label -> text.
    Results quote the exact delivered text with source label and character offsets.
    """
    if isinstance(documents, Mapping):
        texts = {str(k): str(v) for k, v in documents.items()}
    else:
        texts = {d.label: d.text for d in documents}

    def pages(text: str, start: int, end: int) -> list[int] | None:
        if "\f" not in text:
            return None
        return [text.count("\f", 0, start) + 1, text.count("\f", 0, max(start, end - 1)) + 1]

    def header(source: str, text: str, start: int, end: int) -> str:
        pg = pages(text, start, end)
        loc = "" if pg is None else (f" page={pg[0]}" if pg[0] == pg[1] else f" pages={pg[0]}-{pg[1]}")
        return f"[source={source} chars={start}-{end} of {len(text)}{loc}]"

    def read_excerpt(source: str, query: str | None = None, offset: int = 0, length: int = 1500):
        if source not in texts:
            raise CapabilityError(f"unknown source {source!r}; available: {sorted(texts)}")
        text = texts[source]
        if query is None:
            start = min(int(offset), len(text))
            end = min(start + int(length), len(text))
            meta = {"source": source, "mode": "offset", "matches": None,
                    "passages": [{"start": start, "end": end, "pages": pages(text, start, end)}]}
            return ToolResult(f"{header(source, text, start, end)}\n{text[start:end]}", meta)
        low, q = text.lower(), query.lower()
        hits, pos = [], 0
        while len(hits) < 3:
            i = low.find(q, pos)
            if i < 0:
                break
            hits.append(i)
            pos = i + max(1, len(q))
        total = low.count(q) if q else 0
        if not hits:
            return ToolResult(f"[source={source}] no match for {query!r} ({len(text)} chars searched)",
                              {"source": source, "mode": "query", "query": query, "matches": 0, "passages": []})
        parts, passages = [], []
        for i in hits:
            start = max(0, i - length // 2)
            end = min(len(text), start + length)
            parts.append(f"{header(source, text, start, end)}\n{text[start:end]}")
            passages.append({"start": start, "end": end, "pages": pages(text, start, end)})
        return ToolResult("\n\n".join(parts), {"source": source, "mode": "query", "query": query,
                                                "matches": total, "passages": passages})

    desc = ("Read an exact excerpt from one of the assigned documents, by query or by character "
            "offset. Read-only. Quote only text returned by this tool.")
    return Capability(name, desc, EXCERPT_PARAMETERS, read_excerpt, scope="within")
