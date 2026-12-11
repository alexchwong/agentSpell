"""AGENT.md: Markdown instructions plus one fenced JSON metadata block.

The first fenced block whose info string is exactly ``json`` is the metadata; it is removed
from the instructions. Metadata keys:

- ``format`` (required): ``"agentspell.agent/1"``
- ``id`` (required): 1-64 lowercase letters, digits or hyphens
- ``revision`` (required): non-empty string
- ``description`` (required): non-empty string
- ``capabilities`` (optional): ``{"requested": [...], "required": [...]}``; required ⊆ requested
- ``output`` (optional): ``{"type": "text"}`` (default) or ``{"type": "json", "schema": {...}}``

Unknown keys are refused.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any, Mapping

from ._util import NAME_RE, SKILL_NAME_RE, read_limited, sha256_bytes
from .errors import DefinitionError, SchemaError
from .schema import check_schema

FORMAT = "agentspell.agent/1"
_FENCE_RE = re.compile(r"^```json[ \t]*\n(.*?)\n```[ \t]*$", re.S | re.M)
_KEYS = {"format", "id", "revision", "description", "capabilities", "output"}


def check_output_contract(output: Any, where: str) -> dict:
    if output is None:
        return {"type": "text"}
    if not isinstance(output, Mapping):
        raise DefinitionError(f"{where}: output must be an object")
    out = dict(output)
    extra = set(out) - {"type", "schema"}
    if extra:
        raise DefinitionError(f"{where}: unknown output keys {sorted(extra)}")
    if out.get("type") == "text":
        if "schema" in out:
            raise DefinitionError(f"{where}: a text output takes no schema")
        return {"type": "text"}
    if out.get("type") == "json":
        schema = out.get("schema", {})
        try:
            check_schema(schema, where=f"{where}: output.schema")
        except SchemaError as e:
            raise DefinitionError(str(e)) from None
        return {"type": "json", "schema": schema}
    raise DefinitionError(f"{where}: output.type must be 'text' or 'json'")


@dataclass(frozen=True)
class Agent:
    id: str
    revision: str
    description: str
    instructions: str
    requested: tuple[str, ...]
    required: tuple[str, ...]
    output: Mapping[str, Any]
    source_label: str
    source_bytes: bytes = field(repr=False)

    @property
    def digest(self) -> str:
        return sha256_bytes(self.source_bytes)

    @classmethod
    def load(cls, path: str | Path) -> "Agent":
        p = Path(path)
        try:
            data = read_limited(p)
        except (OSError, ValueError) as e:
            raise DefinitionError(f"{p}: {e}") from None
        return cls.from_bytes(data, label=str(p))

    @classmethod
    def generic(cls) -> "Agent":
        data = resources.files("agentspell").joinpath("resources/agents/generic/AGENT.md").read_bytes()
        return cls.from_bytes(data, label="agentspell:generic")

    @classmethod
    def from_text(cls, text: str, *, label: str = "<text>") -> "Agent":
        return cls.from_bytes(text.encode("utf-8"), label=label)

    @classmethod
    def from_bytes(cls, data: bytes, *, label: str) -> "Agent":
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            raise DefinitionError(f"{label}: not UTF-8") from None
        text = text.replace("\r\n", "\n")
        m = _FENCE_RE.search(text)
        if not m:
            raise DefinitionError(f"{label}: no ```json metadata block found")
        try:
            meta = json.loads(m.group(1))
        except json.JSONDecodeError as e:
            raise DefinitionError(f"{label}: metadata block is not valid JSON ({e})") from None
        if not isinstance(meta, dict):
            raise DefinitionError(f"{label}: metadata must be a JSON object")
        unknown = set(meta) - _KEYS
        if unknown:
            raise DefinitionError(f"{label}: unknown metadata keys {sorted(unknown)}")
        if meta.get("format") != FORMAT:
            raise DefinitionError(f"{label}: format must be {FORMAT!r}, got {meta.get('format')!r}")
        aid = meta.get("id")
        if not isinstance(aid, str) or len(aid) > 64 or not SKILL_NAME_RE.match(aid):
            raise DefinitionError(f"{label}: id {aid!r} must be 1-64 lowercase letters, digits or single hyphens")
        for key in ("revision", "description"):
            if not isinstance(meta.get(key), str) or not meta[key].strip():
                raise DefinitionError(f"{label}: {key} must be a non-empty string")
        caps = meta.get("capabilities", {})
        if not isinstance(caps, dict) or set(caps) - {"requested", "required"}:
            raise DefinitionError(f"{label}: capabilities must be {{'requested': [...], 'required': [...]}}")
        lists = {}
        for key in ("requested", "required"):
            val = caps.get(key, [])
            if not isinstance(val, list) or not all(isinstance(x, str) and NAME_RE.match(x) for x in val):
                raise DefinitionError(f"{label}: capabilities.{key} must be a list of capability names")
            if len(set(val)) != len(val):
                raise DefinitionError(f"{label}: capabilities.{key} has duplicates")
            lists[key] = tuple(val)
        missing = set(lists["required"]) - set(lists["requested"])
        if missing:
            raise DefinitionError(f"{label}: required capabilities {sorted(missing)} are not requested")
        output = check_output_contract(meta.get("output"), label)
        instructions = (text[:m.start()] + text[m.end():]).strip()
        if not instructions:
            raise DefinitionError(f"{label}: instructions are empty")
        return cls(aid, meta["revision"].strip(), meta["description"].strip(), instructions,
                   lists["requested"], lists["required"], output, label, data)

    def summary(self) -> dict:
        return {"id": self.id, "revision": self.revision, "source": self.source_label,
                "sha256": self.digest}
