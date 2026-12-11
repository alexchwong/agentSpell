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
| 5 | PR candidate to release | in progress: PR #1 open; self paired qualification passed on `af35414`; remaining owner gates below |

## Verification log

| Date | Commit | What | Result |
|---|---|---|---|
| 2026-12-11 | local changes on `a532c54` | Repo-only owner checks, offline regression suite (98 tests), fresh candidate install and local build smoke | pass; live gates unchanged |
| 2026-12-02 | guide 2nd ed. | `pytest` 90 passed; owner guide reissued for remaining gates (detailed laptop/OpenRouter phase); `tools/qualify.py models`, `providers`, `check` (classified documentation by `compare_artifacts.py`) | pass |
| 2026-12-02 | docs/tooling | `pytest` 89 passed; README/NEWS/DEVEL/.clinerules aligned with other Spell repos; `tools/qualify.py` shipped in the ZIP; `compare_artifacts.py`; `publish.yml`. `compare_artifacts.py` vs `af35414`-equivalent build: documentation_only | pass |
| 2026-12-02 | audit fix | `pytest` 87 passed; dev ZIP smoke incl. installed self job + bare `audit-quotes` | pass |
| 2026-12-02 | M4 | `pytest` 83 passed; workbench driven in headless Chrome: API run (scripted server) and self run with locality | pass |
| 2026-12-02 | M3 | `pytest` 74 passed; dev ZIP offline install smoke; assistant dry run of the self loop from a fresh install (not the owner trial) | pass |
| 2026-12-02 | M2 | `pytest` 55 passed (Python 3.13 Linux; API route against a scripted openai_compat server) | pass |
| 2026-12-02 | M1 | `pytest`; `build_release.py --kind dev --smoke` (Python 3.13, Linux): offline venv install from ZIP, import from separate project | pass |

## Release gates (0.1.0)

A gate is observed, not inferred. Record the candidate SHA, ZIP digest, host and date with each observation. Owner procedure: `docs/owner_release_guide.pdf`.

| Gate | Requirement | State |
|---|---|---|
| G1 CI | PR checks green on the candidate (tests Linux/macOS × 3.10–3.13, candidate build, offline install matrix, installed-CLI smoke) | ✅ `af35414`, run 46822457428 |
| G2 Reproducible artifact | Candidate rebuilt byte-identical on macOS/Linux × 3.10/3.13 and outside CI | ✅ `af35414` ZIP `2cdf8e9c…7252` |
| G3 Self, paired skill qualification | Phone-accessible host, reviewer without/with `quote-evidence`, 0 owner interventions | ✅ `af35414`, 2026-12-02, ChatGPT GPT-6.2 sandbox |
| G4 Installed `audit-quotes` | Bare `audit-quotes` in a finished job directory on a real host | ✅ `af35414`, same trial (closes the `99223de` handover defect) |
| G5 Self recovery, live | Interrupt + `show` resume, duplicate reply, reply after Stop; one dispatch per accepted call | ✅ `1adc58f`, 2026-12-02, ChatGPT GPT-6.2 sandbox: A lost context → `show` → succeeded; B duplicate → notice, no dispatch; C after Stop → exit 3, cancelled, no t2 dispatch; intents = done records in all jobs; 0 owner interventions |
| G6 API, paired | OpenRouter, same reviewer/evidence/grant, without/with skill (`tools/qualify.py api`) | ⬜ owner (credential) |
| G7 Developer example | `examples/harness.py` from a clean project: two reviews, then critique of the first | ⬜ owner (credential) |
| G8 Remote owner experience | Candidate downloaded from GitHub Actions on iPhone, inner ZIP attached to a fresh host | ✅ `1adc58f`, 2026-12-02 (owner-reported download; host verified the 4 artifact files against the artifact's SHA256SUMS; installed MANIFEST byte-identical to the reproduced candidate, ZIP `f446a531…bc31`) |
| G9 Qualification report | `tools/qualify.py collect` over G5/G6 job directories, recorded here | 🟨 G5 part collected by builder (A, B succeeded; C cancelled by design; quote audits A 7+3, B 6+3, 0 unmatched); API part waits for G6 |
| G10 Merge approval | Owner merges PR #1 after G1–G9 on one candidate | ⬜ owner |
| G11 Final artifact | `main-package.yml` builds `agentSpell-main-<sha>`; builder compares package payload with the qualified candidate | ⬜ after merge |
| G12 Publication | Owner approves `publish.yml` for `v0.1.0`; public asset hashes verified | ⬜ after G11 |
| Optional | Local LM Studio API run (`--endpoint lmstudio`) | ⬜ pending, not required |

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
| 2026-12-02 | PR #1 candidate `af35414` (tree `b5708b67…`, ZIP SHA-256 `2cdf8e9c…7252`) | ChatGPT GPT-6.2, Linux sandbox (host label) | paired self run, reviewer without / with quote-evidence, 9 PHF6 papers, `read_excerpt`, default limits | both succeeded; 3 turns, 14 calls, 0 repairs, 0 owner interventions each; with skill 7/7 findings quoted, 14 quotes (8 exact + 6 normalised, 0 unmatched); 14 tool responses byte-identical between conditions (retrieval held constant); bare `audit-quotes` ran in each job directory; 16 CLI invocations | `docs/trials/2026-12-02_self_PHF6_paired_cand-af35414_summary.md` |
| 2026-12-02 | PR #1 candidate `1adc58f` (tree `7da9c042…`, ZIP SHA-256 `f446a531…bc31`; downloaded from Actions, outer artifact `c6fdce6f…`) | ChatGPT GPT-6.2, Linux sandbox (host label) | G5 recovery: reviewer + quote-evidence, 9 PHF6 papers, `read_excerpt`, 30-minute limit; A lost context, B duplicate reply, C reply after Stop | A succeeded (5 turns, 11 calls; t1 delivered full twice), B succeeded (4 turns, 9 calls; duplicate t1 executed nothing), C cancelled (1 turn, 1 call; late t2 refused, exit 3); 0 repairs, 0 owner interventions, 23 job CLI invocations. Builder re-verified from the job directories. Limits: lost request simulated in-process, not a new model session; no in-flight crash recovery live (covered by CI subprocess tests) | `docs/trials/2026-12-02_self_recovery_cand-1adc58f_summary.md` (job directories contain paper text and are not committed) |

Fix from the paired-trial handover: `audit-quotes` resolves the current directory as the job when neither `--job` nor `--result` is given (same resolver as the other job commands); clear nonzero errors for a non-job directory, an unfinished job or a missing result file; the report states its evidence scope (`--result` alone = tool results only). Regression tests cover each handover criterion, and the release smoke now drives a self job and a bare `audit-quotes` through the installed CLI. Re-running the fixed code on the trial's with-skill trace reproduces the native audit exactly (8 exact, 8 normalised).

Fixes from that assessment (P1/P2): labels accept ordinary filenames (parentheses etc.); operator skill states that `reply` is in the printed request, not `requests/*.json`, and how to quote paths; PDF guidance (reading order, no `-layout`, keep page breaks); `read_excerpt` records `meta.matches` and page locators; `agentspell audit-quotes` (exact / normalised / dehyphenated / unmatched).

## Open items and owner decisions

- Open qualification: repeat G3 and G5 on the CLI-fix candidate; then record G6, G7, updated G9,
  and G10–G12. Earlier self observations above apply to the named historical candidates only.
- **Owner decision (2026-12-11): fix both CLI issues before 0.1.0 and repeat G3/G5.** `result`
  now reports read-only progress for an unfinished self job, and `stop` exits 0 when it records
  Stop. A terminal cancelled `result` still exits 1. This supersedes the deferral recommendation
  in the second-edition owner guide.
- A commit after a qualified candidate changes the candidate. Requalify only when the package payload changes (wheel contents other than README-derived metadata, installer, operator `SKILL.md`, examples); compare with `scripts/compare_artifacts.py`.
- Context-window preflight is not implemented: modelSpell exposes no reliable per-request token count before sending. Provider errors are preserved verbatim (sanitised).
- Builds are byte-reproducible across OS and Python versions: wheel and ZIP entries are stored uncompressed with fixed timestamps and modes (DEFLATE output varied with the zlib version: the first PR #1 candidate `ba0ff54a…` could not be reproduced locally). The PR workflow now rebuilds the candidate on macOS/Linux × Python 3.10/3.13 and requires identical bytes.
- Windows is supported through WSL2 only (job locking uses `fcntl`).

### Owner-check automation handoff — 2026-12-11

- Added `scripts/owner_checks.py` and offline regression tests. The command reference and evidence
  handling rules are in `DEVEL.md` under **Owner release checks for PR #1 / 0.1.0**. No shipped
  files, release workflow, or GitHub settings changed; no commit or push was made.
- **Observed on Linux x86_64 / Python 3.13.13:** PR #1 was open at
  `a532c545697146f5e5a4ae11ab901ffda0fa8251`. All 13 jobs in run `46889422065` passed.
  The owner-account announcement identified tested commit `35a2cbad18bce320f35dcd8a3a08f4d64e820e94`,
  tree `f298a6071b0614b7d219ed08b3917e91d7dcacb8`, and ZIP SHA-256
  `6e96d5d6df713ea432dcf545ff0311380ab164361e4c723d55cfb8002674f0bf`. Downloaded the named
  artifact, checked the outer asset set/digests and inner ZIP provenance/integrity, and installed
  the candidate in a fresh venv without package-index access. The local-ZIP input path passed too.
- **Verification:** `python -m pytest -q` in `.venv`: 98 passed. The offline dev-build smoke
  passed, including an independent-project import and an installed self job with bare `audit-quotes`.
  Comparing that dev ZIP to the downloaded candidate returned `provenance_only` (only the manifest
  and checksum file differed), with no requalification indicated for this tooling change. The dev
  ZIP was built from a dirty working tree and is not a release candidate.
- **B1 read-only audit:** GitHub returned no active rules for `main`; the `release` environment
  lookup returned HTTP 404 (not found or inaccessible to the current caller). The owner should
  confirm settings in GitHub and configure missing protections before proceeding. Audit and preflight
  JSON records are in the local temporary workspace `/tmp/agentspell-owner.OtEbXXNQ/`.
- **Not run:** PHF6 PDF extraction and G6/G7; no paper directory or model/provider was supplied.
  The OpenRouter key was not inspected or tested, and no OpenRouter calls were made. G9 still needs
  the API evidence. G10–G12 remain pending: no merge, no live final-artifact verification, no
  publication. Fixtures exercise the G11 decision, including rejection of a changed payload;
  that does not qualify the eventual final artifact. See the later CLI follow-up for the owner's decision.

### CLI follow-up — 2026-12-11

- Applied the owner-approved fixes locally on `devel`. Offline verification on Linux / Python
  3.13.13: 99 tests passed; dev-build smoke passed. Comparing the dirty-tree smoke ZIP with
  `35a2cba` returned `payload_changed` (`requalify: self`). No new PR candidate was produced.
- Confirmed the owner-supplied directory contains nine PDFs; no paper text was inspected or sent.
  The owner authorized G6/G7 with requested model `qwen/qwen3.8-27B` and any tool-capable provider,
  up to US$10 total. The model ID and provider have not been verified.
  No paid runs were started and the credential was not checked. Run against the replacement
  candidate, not the old artifact. No live gate was marked passed.
