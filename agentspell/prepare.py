"""Preflight: resolve and validate everything before the first model turn.

Python, the CLI and the workbench all build their RunSpec here."""
from __future__ import annotations

from pathlib import Path

from ._util import new_run_id
from .agent import Agent, check_output_contract
from .capabilities import Capability
from .documents import normalise_context
from .engine import Limits, RunSpec
from .errors import DefinitionError, PreflightError
from .skills import load_skills


def resolve_agent(agent) -> Agent:
    if isinstance(agent, Agent):
        return agent
    if agent == "generic":
        return Agent.generic()
    if isinstance(agent, (str, Path)):
        return Agent.load(agent)
    raise PreflightError(f"agent must be an Agent, a path or 'generic', got {type(agent).__name__}")


def prepare(agent, task: str, *, route: str, context=(), capabilities=(), skills=(),
            output=None, limits: Limits | None = None, local_only: bool = False,
            route_info: dict | None = None, run_id: str | None = None) -> RunSpec:
    agent = resolve_agent(agent)
    if not isinstance(task, str) or not task.strip():
        raise PreflightError("task must be a non-empty string")
    try:
        docs = normalise_context(context)
    except (TypeError, ValueError) as e:
        raise PreflightError(f"context: {e}") from None
    skill_list = load_skills(skills)

    granted: dict[str, Capability] = {}
    for c in capabilities or ():
        if not isinstance(c, Capability):
            raise PreflightError(f"capabilities must be Capability objects, got {type(c).__name__}")
        if c.name in granted:
            raise PreflightError(f"capability {c.name!r} registered twice")
        granted[c.name] = c

    eligible: dict[str, Capability] = {}
    withheld: list[dict] = []
    for name in agent.requested:
        cap = granted.get(name)
        if cap is None:
            continue
        if local_only and cap.scope != "within":
            withheld.append({"name": name, "reason": f"local_only withholds scope {cap.scope!r} capabilities"})
            continue
        eligible[name] = cap
    for name in granted:
        if name not in agent.requested:
            withheld.append({"name": name, "reason": f"not requested by agent {agent.id!r}"})

    def why_missing(name: str) -> str:
        for w in withheld:
            if w["name"] == name:
                return w["reason"]
        if name not in agent.requested:
            return f"not requested by agent {agent.id!r}"
        return "not granted by the host"

    problems = []
    for name in agent.required:
        if name not in eligible:
            problems.append(f"agent {agent.id} requires {name!r}: {why_missing(name)}")
    for sk in skill_list:
        for name in sk.required_capabilities:
            if name not in eligible:
                problems.append(f"skill {sk.name} requires {name!r}: {why_missing(name)}")
    if problems:
        raise PreflightError("; ".join(problems))

    try:
        out = check_output_contract(output, "caller output") if output is not None else dict(agent.output)
    except DefinitionError as e:
        raise PreflightError(str(e)) from None

    return RunSpec(
        run_id=run_id or new_run_id(), route=route, agent=agent, skills=skill_list, task=task,
        documents=docs, capabilities=eligible, withheld=withheld, output=out,
        limits=limits or Limits(), local_only=bool(local_only), route_info=dict(route_info or {}),
    )
