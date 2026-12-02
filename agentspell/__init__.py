"""agentSpell: run one agent on one assignment.

Blocking API route::

    from agentspell import Agent, run, model, excerpt_reader, Document
    reviewer = Agent.load("reviewer/AGENT.md")
    result = run(reviewer, "Review the evidence", context=[paper], model=binding,
                 capabilities=[excerpt_reader([paper])])

Self route (the active coding assistant answers each turn): ``start_self``, ``advance_self``,
``show_self``, ``stop_self``, or the ``agentspell`` CLI.
"""
from ._version import __version__
from .agent import Agent
from .api_route import ModelBinding, StopHandle, model, run
from .capabilities import Capability, ToolResult, capability, excerpt_reader
from .documents import Document
from .engine import Limits
from .errors import (AgentSpellError, CapabilityError, DefinitionError, PreflightError, SchemaError,
                     SubmissionError)
from .result import RunResult
from .selfroute import Exchange, advance_self, result_self, show_self, start_self, stop_self
from .skills import WorkerSkill, load_skill

__all__ = [
    "__version__", "Agent", "WorkerSkill", "load_skill", "Document", "Capability", "ToolResult", "capability",
    "excerpt_reader", "Limits", "ModelBinding", "model", "run", "StopHandle", "RunResult",
    "AgentSpellError", "DefinitionError", "PreflightError", "SchemaError", "SubmissionError",
    "CapabilityError", "start_self", "advance_self", "show_self", "stop_self", "result_self", "Exchange",
]
