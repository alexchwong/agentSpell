# agentSpell status

Plan: `docs/agentSpell_development_plan_v1.4.md` · Target release 0.1.0

## Branches

| Branch | Note |
|---|---|
| `main` | `271fff6` initial README (owner). Untouched by assistants. |
| `devel` | Created from `main` @ `271fff6` on 2026-12-02. |

## Milestones

| # | Milestone | State |
|---|---|---|
| 0 | Bootstrap (plan, AGENTS.md, CLAUDE.md, STATUS, CI) | done |
| 1 | Installable skeleton | done: in-tree backend, wheel, offline ZIP, install.py, ci / pr-release-checks / main-package workflows |
| 2 | Callable agent | done (deterministic): loaders, skill selection, generic agent, preflight, snapshots, capabilities, bounded loop, Stop, results, modelSpell adapter, example harness. Live OpenRouter trial pending (needs owner credential). |
| 3 | Early self feasibility and recovery | implemented; **awaiting owner phone trial** with the dev ZIP (see below) |
| 4 | Browser workbench | not started |
| 5 | PR candidate to release | not started |

## Verification log

| Date | Commit | What | Result |
|---|---|---|---|
| 2026-12-02 | M3 | `pytest` 74 passed; dev ZIP offline install smoke; assistant dry run of the self loop from a fresh install (not the owner trial) | pass |
| 2026-12-02 | M2 | `pytest` 55 passed (Python 3.13 Linux; API route against a scripted openai_compat server) | pass |
| 2026-12-02 | M1 | `pytest`; `build_release.py --kind dev --smoke` (Python 3.13, Linux): offline venv install from ZIP, import from separate project | pass |

## Phone trial input (M3)

| Item | Value |
|---|---|
| Dev ZIP | `agentspell-0.1.0-393f82a.zip` (built from `devel` @ `393f82a`, clean tree) |
| SHA-256 | `125ba5661d214cbb6844fc9b5af842c8a34d89136406b0db44fd65386bf2ad2f` |
| Assistant dry run | 2026-12-02, Claude Code cloud workspace, fresh install from the ZIP, synthetic note: start + 2 advances, 2 excerpts dispatched, succeeded, 0 owner interventions; late reply refused (exit 3). Not the owner trial. |

## Open items and owner decisions

- **Phone trial pending (M3).** Owner runs the dev ZIP on a phone-accessible host with one prompt; record host/version, CLI invocations, host actions, owner interventions (target 0) here.
- Live OpenRouter trial pending (needs owner credential).
- Context-window preflight is not implemented: modelSpell exposes no reliable per-request token count before sending. Provider errors are preserved verbatim (sanitised).
- Windows is supported through WSL2 only (job locking uses `fcntl`).
