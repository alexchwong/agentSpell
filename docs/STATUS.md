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
| 3 | Early self feasibility and recovery | normal-path phone trial **passed** on dev `393f82a` (ChatGPT sandbox host, 0 owner interventions); P1 fixes applied. Recovery trial (interrupt/resume/duplicate/after-Stop) still to be run live on the PR candidate. |
| 4 | Browser workbench | done: `agentspell ui` / release `ui.py`; agent select/upload/edit, ordered skills, evidence (inline or tool-only), tools, model listing, route, locality ("Keep within this host" for self), Check/Run/Stop/Rerun, answer first, tool calls with match counts, events, run details with digests, self pending turn + pasted reply, credential-free report with quote audit. Checked in headless Chrome (no console errors). |
| 5 | PR candidate to release | in progress: qualification tooling (`scripts/qualify.py`), CHANGELOG; PR opened for the candidate artifact |

## Verification log

| Date | Commit | What | Result |
|---|---|---|---|
| 2026-12-02 | audit fix | `pytest` 87 passed; dev ZIP smoke incl. installed self job + bare `audit-quotes` | pass |
| 2026-12-02 | M4 | `pytest` 83 passed; workbench driven in headless Chrome: API run (scripted server) and self run with locality | pass |
| 2026-12-02 | M3 | `pytest` 74 passed; dev ZIP offline install smoke; assistant dry run of the self loop from a fresh install (not the owner trial) | pass |
| 2026-12-02 | M2 | `pytest` 55 passed (Python 3.13 Linux; API route against a scripted openai_compat server) | pass |
| 2026-12-02 | M1 | `pytest`; `build_release.py --kind dev --smoke` (Python 3.13, Linux): offline venv install from ZIP, import from separate project | pass |

## Phone trial input (M3)

| Item | Value |
|---|---|
| Dev ZIP | `agentspell-0.1.0-393f82a.zip` (built from `devel` @ `393f82a`, clean tree) |
| SHA-256 | `125ba5661d214cbb6844fc9b5af842c8a34d89136406b0db44fd65386bf2ad2f` |
| Assistant dry run | 2026-12-02, Claude Code cloud workspace, fresh install from the ZIP, synthetic note: start + 2 advances, 2 excerpts dispatched, succeeded, 0 owner interventions; late reply refused (exit 3). Not the owner trial. |

## Trials

| Date | Build | Host | Task | Result | Record |
|---|---|---|---|---|---|
| 2026-12-02 | dev `393f82a` (ZIP SHA-256 `125ba566…ad2f`) | ChatGPT GPT-6.2, Linux sandbox (host label, not attested) | reviewer + quote-evidence, 9 PHF6/CHIP papers, `read_excerpt`, self | succeeded; 4 turns, 20 calls, 0 repairs, 0 owner interventions, 96 s; quotes 11/13 normalised matches, 2 need column reconstruction; 2 failed starts (escaped path; label rejected parentheses) | `docs/trials/2026-12-02_self_PHF6_dev-393f82a_assessment.md` |
| 2026-12-02 | PR #1 candidate `99223de` (ZIP SHA-256 `53b05943…e907`) | ChatGPT GPT-6.2, conversation sandbox (host label) | paired self run, reviewer without / with quote-evidence, 9 PHF6 papers (plain `pdftotext`), `read_excerpt` | both succeeded; 3 turns, 15 calls, 0 repairs, 0 owner interventions each; with skill 8/8 findings quoted, 16 quotes (8 exact + 8 normalised, 0 unmatched), all located in the PDF text; retrieval held constant by the host. **Defect:** bare `agentspell audit-quotes` in a job directory failed (exit 2) — fixed after this candidate | `docs/trials/2026-12-02_self_PHF6_paired_cand-99223de_handover.md` (trace archives contain owner research text and are not committed) |

Fix from the paired-trial handover: `audit-quotes` resolves the current directory as the job when neither `--job` nor `--result` is given (same resolver as the other job commands); clear nonzero errors for a non-job directory, an unfinished job or a missing result file; the report states its evidence scope (`--result` alone = tool results only). Regression tests cover each handover criterion, and the release smoke now drives a self job and a bare `audit-quotes` through the installed CLI. Re-running the fixed code on the trial's with-skill trace reproduces the native audit exactly (8 exact, 8 normalised).

Fixes from that assessment (P1/P2): labels accept ordinary filenames (parentheses etc.); operator skill states that `reply` is in the printed request, not `requests/*.json`, and how to quote paths; PDF guidance (reading order, no `-layout`, keep page breaks); `read_excerpt` records `meta.matches` and page locators; `agentspell audit-quotes` (exact / normalised / dehyphenated / unmatched).

## Open items and owner decisions

- Live recovery trial (M3) and paired with/without-skill qualification on both routes (M5) pending on the PR candidate.
- Live OpenRouter trial pending (needs owner credential).
- Context-window preflight is not implemented: modelSpell exposes no reliable per-request token count before sending. Provider errors are preserved verbatim (sanitised).
- Builds are byte-reproducible across OS and Python versions: wheel and ZIP entries are stored uncompressed with fixed timestamps and modes (DEFLATE output varied with the zlib version: the first PR #1 candidate `ba0ff54a…` could not be reproduced locally). The PR workflow now rebuilds the candidate on macOS/Linux × Python 3.10/3.13 and requires identical bytes.
- Windows is supported through WSL2 only (job locking uses `fcntl`).
