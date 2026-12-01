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
| 3 | Early self feasibility and recovery | not started |
| 4 | Browser workbench | not started |
| 5 | PR candidate to release | not started |

## Verification log

| Date | Commit | What | Result |
|---|---|---|---|
| 2026-12-02 | M2 | `pytest` 55 passed (Python 3.13 Linux; API route against a scripted openai_compat server) | pass |
| 2026-12-02 | M1 | `pytest`; `build_release.py --kind dev --smoke` (Python 3.13, Linux): offline venv install from ZIP, import from separate project | pass |

## Open items and owner decisions

- none yet
