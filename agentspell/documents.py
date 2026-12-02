"""Caller-assigned evidence."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from ._util import sha256_bytes

# Labels are display names and lookup keys only; staged files get a separate sanitised name.
# Any printable text up to 200 characters, without path separators or surrounding spaces.
LABEL_RE = re.compile(r"^(?!\.{1,2}$)(?!\s)(?!.*\s$)[^\x00-\x1f\x7f/\\]{1,200}$")


@dataclass(frozen=True)
class Document:
    """One piece of evidence. ``inline=True`` puts the full text in the prompt; ``inline=False``
    lists only its label and size, and the text is reachable through a capability such as
    :func:`agentspell.excerpt_reader`."""

    label: str
    text: str
    inline: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.label, str) or not LABEL_RE.match(self.label):
            raise ValueError(f"document label {self.label!r} must be 1-200 printable characters without "
                             "'/', '\\', control characters or leading/trailing spaces")
        if not isinstance(self.text, str):
            raise TypeError("document text must be a str")

    @classmethod
    def from_path(cls, path: str | Path, *, label: str | None = None, inline: bool = True) -> "Document":
        p = Path(path)
        text = p.read_bytes().decode("utf-8", errors="replace")
        return cls(label or p.name, text, inline)

    @property
    def digest(self) -> str:
        return sha256_bytes(self.text.encode("utf-8"))


def normalise_context(items) -> list[Document]:
    """Accept str, Document or a finished RunResult (its text) and return Documents with unique labels."""
    docs: list[Document] = []
    for i, item in enumerate(items or ()):
        if isinstance(item, Document):
            docs.append(item)
        elif isinstance(item, str):
            docs.append(Document(f"context-{i + 1}", item))
        elif hasattr(item, "run_id") and hasattr(item, "text"):
            if item.text is None:
                raise ValueError(f"context item {i + 1}: run {item.run_id} has no text (status {item.status})")
            docs.append(Document(f"{item.run_id}", item.text))
        else:
            raise TypeError(f"context item {i + 1}: expected str, Document or RunResult, got {type(item).__name__}")
    seen: set[str] = set()
    for d in docs:
        if d.label in seen:
            raise ValueError(f"duplicate context label {d.label!r}")
        seen.add(d.label)
    return docs
