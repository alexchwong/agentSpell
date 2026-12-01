"""Worker SKILL.md loader: a declarative subset of the Agent Skills format.

Accepted frontmatter (between ``---`` lines at the top of a UTF-8 file):

- ``name`` (required): 1-64 lowercase ASCII letters, digits or hyphens; no leading, trailing
  or consecutive hyphens.
- ``description`` (required, ≤1024 characters), ``license``, ``compatibility`` (≤500),
  ``allowed-tools`` (experimental; recorded, grants nothing).
- ``metadata``: one indented map of string keys to string values. agentSpell reads
  ``agentspell.required_capabilities``: a JSON array of distinct capability names.

Values are single-line plain or quoted (``'...'`` / ``"..."``) strings. Not supported (refused
with the file and field): block scalars (``|``, ``>``), flow collections (``[...]``,
``{...}``), anchors, aliases, tags, multi-line values, nested maps below ``metadata``,
unknown top-level keys and duplicate keys. Vendor frontmatter such as ``model:``,
``context: fork``, ``hooks:`` or ``user-invocable:`` is refused as an unknown key.
The body after the frontmatter is the procedure; it must be non-empty. Files are read as
text only: links, commands and scripts in them are never followed or executed.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from ._util import NAME_RE, SKILL_NAME_RE, read_limited, sha256_bytes
from .errors import DefinitionError

TOP_KEYS = {"name", "description", "license", "compatibility", "allowed-tools", "metadata"}
REQ_KEY = "agentspell.required_capabilities"
_KEY_RE = re.compile(r"^([A-Za-z0-9_.-]+|\"[^\"]*\"|'[^']*'):(?:[ \t]+(.*))?$")
_BAD_START = tuple("[{>|&*!%@`")


def _scalar(raw: str, where: str) -> str:
    v = raw.strip()
    if not v:
        return ""
    if v[0] == '"':
        if len(v) < 2 or not v.endswith('"'):
            raise DefinitionError(f"{where}: unterminated double-quoted value")
        try:
            return json.loads(v)
        except json.JSONDecodeError:
            raise DefinitionError(f"{where}: invalid double-quoted value") from None
    if v[0] == "'":
        if len(v) < 2 or not v.endswith("'"):
            raise DefinitionError(f"{where}: unterminated single-quoted value")
        inner = v[1:-1]
        if re.search(r"(?<!')'(?!')", inner):
            raise DefinitionError(f"{where}: stray quote inside single-quoted value")
        return inner.replace("''", "'")
    if v.startswith(_BAD_START):
        raise DefinitionError(f"{where}: unsupported YAML form {v[:12]!r} (use a single-line string)")
    if " #" in v:
        v = v.split(" #", 1)[0].rstrip()
    if ": " in v:
        raise DefinitionError(f"{where}: quote values containing ': '")
    return v


def _key(raw: str) -> str:
    if raw[:1] in "\"'":
        return raw[1:-1]
    return raw


def parse_frontmatter(text: str, label: str) -> tuple[dict, str]:
    lines = text.split("\n")
    if not lines or lines[0].rstrip() != "---":
        raise DefinitionError(f"{label}: must start with '---' frontmatter")
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].rstrip() == "---")
    except StopIteration:
        raise DefinitionError(f"{label}: frontmatter has no closing '---'") from None
    fm: dict = {}
    i = 1
    while i < end:
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        if line[0] in " \t":
            raise DefinitionError(f"{label}: line {i + 1}: unexpected indentation")
        m = _KEY_RE.match(line.rstrip())
        if not m:
            raise DefinitionError(f"{label}: line {i + 1}: expected 'key: value'")
        key, val = _key(m.group(1)), m.group(2)
        if key in fm:
            raise DefinitionError(f"{label}: duplicate key {key!r}")
        if key not in TOP_KEYS:
            raise DefinitionError(f"{label}: unknown top-level key {key!r} (supported: {sorted(TOP_KEYS)})")
        if key == "metadata":
            if val is not None and val.strip():
                raise DefinitionError(f"{label}: metadata must be an indented map on the following lines")
            meta: dict[str, str] = {}
            indent = None
            i += 1
            while i < end:
                sub = lines[i]
                if not sub.strip() or sub.lstrip().startswith("#"):
                    i += 1
                    continue
                if sub[0] not in " \t":
                    break
                ind = len(sub) - len(sub.lstrip(" \t"))
                if indent is None:
                    indent = ind
                elif ind != indent:
                    raise DefinitionError(f"{label}: metadata line {i + 1}: inconsistent indentation (nested maps are unsupported)")
                sm = _KEY_RE.match(sub.strip())
                if not sm or sm.group(2) is None or not sm.group(2).strip():
                    raise DefinitionError(f"{label}: metadata line {i + 1}: expected 'key: value' with a string value")
                mk = _key(sm.group(1))
                if mk in meta:
                    raise DefinitionError(f"{label}: duplicate metadata key {mk!r}")
                meta[mk] = _scalar(sm.group(2), f"{label}: metadata.{mk}")
                i += 1
            fm[key] = meta
            continue
        if val is None or not val.strip():
            raise DefinitionError(f"{label}: {key} needs a single-line value")
        fm[key] = _scalar(val, f"{label}: {key}")
        i += 1
    body = "\n".join(lines[end + 1:]).strip()
    return fm, body


@dataclass(frozen=True)
class WorkerSkill:
    name: str
    description: str
    procedure: str
    required_capabilities: tuple[str, ...]
    frontmatter: dict = field(repr=False)
    source_label: str = ""
    source_bytes: bytes = field(default=b"", repr=False)

    @property
    def digest(self) -> str:
        return sha256_bytes(self.source_bytes)

    @classmethod
    def from_bytes(cls, data: bytes, *, label: str, dir_name: str | None = None) -> "WorkerSkill":
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            raise DefinitionError(f"{label}: not UTF-8") from None
        text = text.replace("\r\n", "\n").lstrip("﻿")
        fm, body = parse_frontmatter(text, label)
        name = fm.get("name")
        if not isinstance(name, str) or not (1 <= len(name) <= 64) or not SKILL_NAME_RE.match(name):
            raise DefinitionError(f"{label}: name {name!r} must be 1-64 lowercase letters, digits or single hyphens")
        if dir_name is not None and dir_name != name:
            raise DefinitionError(
                f"{label}: packaged skill directory {dir_name!r} does not match name {name!r}; "
                f"rename the directory, or pass a copy of the file under another filename so it is staged as {name}/SKILL.md")
        desc = fm.get("description")
        if not isinstance(desc, str) or not desc.strip():
            raise DefinitionError(f"{label}: description is required")
        if len(desc) > 1024:
            raise DefinitionError(f"{label}: description exceeds 1024 characters")
        if len(fm.get("compatibility", "")) > 500:
            raise DefinitionError(f"{label}: compatibility exceeds 500 characters")
        meta = fm.get("metadata", {})
        req: tuple[str, ...] = ()
        if REQ_KEY in meta:
            try:
                arr = json.loads(meta[REQ_KEY])
            except json.JSONDecodeError:
                raise DefinitionError(f"{label}: metadata.{REQ_KEY} must be a JSON array string") from None
            if (not isinstance(arr, list) or not all(isinstance(x, str) and NAME_RE.match(x) for x in arr)
                    or len(set(arr)) != len(arr)):
                raise DefinitionError(f"{label}: metadata.{REQ_KEY} must list distinct capability names")
            req = tuple(arr)
        if not body:
            raise DefinitionError(f"{label}: procedure (body after frontmatter) is empty")
        return cls(name, desc.strip(), body, req, fm, label, data)

    def summary(self) -> dict:
        return {"name": self.name, "source": self.source_label, "sha256": self.digest,
                "required_capabilities": list(self.required_capabilities)}


def load_skill(path: str | Path) -> WorkerSkill:
    """Load a worker skill. A file named exactly ``SKILL.md`` is a packaged skill and its
    directory name must equal the skill name; any other filename is a loose attachment."""
    p = Path(path)
    try:
        data = read_limited(p)
    except (OSError, ValueError) as e:
        raise DefinitionError(f"{p}: {e}") from None
    dir_name = p.resolve().parent.name if p.name == "SKILL.md" else None
    return WorkerSkill.from_bytes(data, label=str(p), dir_name=dir_name)


def load_skills(items) -> list[WorkerSkill]:
    """Load an ordered selection (paths or WorkerSkill objects); refuse duplicate names."""
    out: list[WorkerSkill] = []
    seen: dict[str, str] = {}
    for item in items or ():
        sk = item if isinstance(item, WorkerSkill) else load_skill(item)
        if sk.name in seen:
            raise DefinitionError(f"duplicate active skill {sk.name!r}: {seen[sk.name]} and {sk.source_label}")
        seen[sk.name] = sk.source_label
        out.append(sk)
    return out
