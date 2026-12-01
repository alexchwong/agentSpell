"""Public exceptions."""
from __future__ import annotations


class AgentSpellError(Exception):
    """Base class for errors raised by agentSpell itself."""


class DefinitionError(AgentSpellError):
    """An AGENT.md or worker SKILL.md is invalid. The message names the file and field."""


class PreflightError(AgentSpellError):
    """The run cannot start; raised before any model turn is spent."""


class SchemaError(AgentSpellError):
    """A JSON Schema uses a keyword or dialect outside the supported subset."""


class SubmissionError(AgentSpellError):
    """A self-route reply was refused without consuming the pending turn.

    ``kind`` is one of ``"unreadable"``, ``"wrong_run"``, ``"stale"``, ``"late"``,
    ``"no_pending"``.
    """

    def __init__(self, kind: str, message: str, *, pending_turn: str | None = None):
        super().__init__(message)
        self.kind = kind
        self.pending_turn = pending_turn


class CapabilityError(Exception):
    """Raise from a capability only when the failure is known to have had no external effect.

    The runner returns a sanitised error result under the call ID and the run continues
    within its allowance. Any other exception raised after invocation is treated as an
    uncertain outcome: the batch stops and the call is never replayed.
    """
