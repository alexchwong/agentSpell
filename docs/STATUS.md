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
| G1 CI | PR checks green on the candidate (tests Linux/macOS × 3.10–3.13, candidate build, offline install matrix, installed-CLI smoke) | ✅ `887dc0f`, all 13 jobs in run `48708153917` |
| G2 Reproducible artifact | Candidate rebuilt byte-identical on macOS/Linux × 3.10/3.13 and outside CI | ✅ `887dc0f`; CI matrix and local rebuild matched |
| G3 Self, paired skill qualification | Compatible assistant host, reviewer without/with `quote-evidence`, 0 owner interventions | ✅ `887dc0f`, paired desktop runs |
| G4 Installed `audit-quotes` | Bare `audit-quotes` in a finished job directory on a real host | ✅ `887dc0f`, both G3 jobs |
| G5 Self recovery, live | Lost request + `show` resume, duplicate reply, read-only progress, reply after Stop; one dispatch per accepted call | ✅ `887dc0f`, desktop recovery scenarios |
| G6 API, paired | OpenRouter, same reviewer/evidence/grant, without/with skill (`tools/qualify.py api`) | ✅ `887dc0f`; carried forward from live-tested dev ZIP (`provenance_only`) |
| G7 Developer example | `examples/harness.py` from a clean project: two reviews, then critique of the first | ✅ `887dc0f`; carried forward from the same dev ZIP |
| G8 Remote owner experience | Historical phone download and attachment trial; no repeat required | ✅ `1adc58f`, 2026-12-02 (owner-reported download; host verified the four files and installed manifest) |
| G9 Qualification report | `tools/qualify.py collect` over successful self and API job directories, with cancellation and read-only evidence recorded separately | ✅ `887dc0f`, combined report verified |
| G10 Merge approval | Owner merges PR #1 after G1–G9 on one candidate | ⬜ owner |
| G11 Final artifact | `main-package` builds `agentSpell-main-<sha>` and verifies it against the merged PR's qualified candidate | ⬜ after merge |
| G12 Publication | `main-package` publishes `v0.1.0` after G11 and verifies the tag and all five public assets | ⬜ after G11 |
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

- **Owner decision (2026-12-11):** phone orchestration was a temporary constraint while the owner
  had no computer access. A compatible desktop host qualifies. Keep the historical G8 record;
  no phone repeat is required. This does not waive the self tests or merge and publication approvals.
- **Owner decision:** merging the qualified PR is the only release approval. No `release`
  environment or manual dispatch. Keep `main` protection and automate G11–G12 after merge.
- Candidate `887dc0f` is qualified. Its exact ZIP is the digest-pinned reference for the
  replacement workflow's required `release-qualification` job.

### Release history reset

- Restored `main` to `271fff6` and `devel` to `34f581c`, the two parents of the first merge.
  PRs #1 and #2 and failed runs `48713641127` and `48716078799` remain historical records;
  neither published. `main` protection was restored after the rewind.
- The two failed runs depended on an Actions PR association that disappeared and on a PR
  comment that was never required by CI. The replacement workflow binds the PR candidate
  to the exact head, tested tree, ordered parents, run, artifact ID and ZIP digest before merge.
  The post-merge workflow uses that CI record, not comments or the run's PR association.
  G10–G12 remain pending for the replacement release PR.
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

### Replacement candidate verification — 2026-12-11

- PR #1 is open at `7a7f99893baa8b0e7c4ed1cc0e34e8b005f82b54`. Run `48701656403`, attempt 1,
  completed with all 13 jobs green. Downloaded artifact `agentSpell-candidate-pr1-759f607`;
  verified its outer checksums, inner ZIP and manifest, and checked the tested commit's tree
  and parent against GitHub. Against `35a2cba`, the verdict is `payload_changed` (`requalify: self`).
- All nine supplied PDFs passed local extraction checks. The public OpenRouter catalog returned
  lowercase model ID `qwen/qwen3.8-27b` and a tool-capable `chutes/fp8` route. Neither key
  validation nor paid inference was performed. G3/G5 and G6/G7 remain unrun for this candidate.
- At verification, PR #1's latest **Current candidate** comment still named `35a2cba`.
  The qualification driver checks the announcement against the current head and therefore
  blocks on this stale comment. No PR comment or gate was changed. The owner account can post
  the following verified announcement before running the qualification driver:

  **Current candidate → `759f607`**

  | Field | Value |
  |---|---|
  | Workflow run | 48701656403, attempt 1 (13/13 jobs green) |
  | Artifact | `agentSpell-candidate-pr1-759f607` |
  | Tested commit / tree | `759f6074065fa42c6551b52ad7c8e2c3821482b6` / `eaf927d6255486f7dbcf2d6a8a2f836fb0742ca9` |
  | PR head | `7a7f99893baa8b0e7c4ed1cc0e34e8b005f82b54` |
  | ZIP SHA-256 | `d07f0f5a76d482c861e15009ca1dfb64326db381e8756e477ba7752341c92420` |

  Payload comparison against `35a2cba`: `payload_changed` (self). Repeat G3 and G5; do not merge
  on the strength of CI alone.

### OpenRouter trials on `759f607` — 2026-12-11

Ran the installed candidate on Linux x86_64 / Python 3.13.13, using the nine owner-supplied PDFs,
model `qwen/qwen3.8-27b`, and the shipped limits. The replacement candidate announcement was
posted on PR #1 (comment `7608237942`). No separate credential check or account-setting change
was made. Full job evidence stays in the private workspace
`/tmp/agentspell-live-759f607.cNTRIbcP/`; do not commit it.

| Attempt | Pinned provider | G6 baseline | G6 with quote-evidence |
|---|---|---|---|
| 1 | `chutes/fp8` | HTTP 404, zero-data-retention guardrail excluded route, 0 turns | Same route rejection, 0 turns |
| 2 | `near-ai/fp8` | Turn limit, 12 turns / 24 calls | Tool-call limit, 7 turns / 23 calls |
| 3 | `deepinfra/fp8` | Succeeded, 5 turns / 21 calls; 2 exact quotes and 3 unmatched | Turn limit, 12 turns / 24 calls; no completed answer |

Attempt 3 matched the paired-run controls, but G6 requires both variants to succeed and the skill
run to supply matching quotes. **G6 did not pass.** Recorded G6 model-turn charges total US$0.04784;
the unmodified G7 harness does not report cost, so this is not a billing total.

**G7 did not pass.** Ran the shipped harness separately in an empty project on `deepinfra/fp8`.
Both independent reviews returned `limit_exhausted`; the first hit the tool-call limit and the
critique was not reached. No passing G6/G7 evidence was recorded. The next decision is whether to
authorize a different model; do not loosen the shipped limits to obtain a pass. G3/G5 are separate
self-route trials and were not repeated in this run.

### Per-turn tool cap and OpenRouter rerun — 2026-12-11

- Owner requested 20 tool calls per model turn rather than 24 per run, with the 12-model-turn
  default unchanged. The shared runner rejects oversized batches before dispatch; it keeps
  counting total tool calls for reporting. Updated CLI, self request metadata, the workbench,
  and migration notes. Existing self jobs retain their original cumulative budget.
- Verified on Linux x86_64 / Python 3.13.13: 101 offline tests, installed-package smoke, and ZIP
  asset checksums passed. The rerun used the installed local dev ZIP built from the working
  tree at `7a7f998`, SHA-256 `018f05e306a6f8ef969655aa4dd98277bd09ec10c155c239e122b25305601171`,
  with the same nine inputs and `qwen/qwen3.8-27b` pinned to `deepinfra/fp8`.
- **G6 procedure passed on the local build.** Baseline: 11 turns, 36 calls, 4 exact + 1 normalised
  quote matches, 8 unmatched. With quote-evidence: 7 turns, 22 calls, 11 normalised matches,
  7 unmatched. The shipped checker confirmed all pair controls. Quote matching does not establish
  that a quote supports a finding. G6 rerun reported US$0.05898; G7 provides no cost telemetry.
- **G7 procedure passed on the local build.** Both independent reviews and the critique
  succeeded. Both reviews saw only the papers; the critique also saw the first review's run ID.
  Full evidence remains private at `/tmp/agentspell-turn-cap.yGrCmUoA/`.
- No changes were committed or pushed. The dev ZIP is not a GitHub candidate, and the artifact
  comparison against `759f607` returned `payload_changed` (API, self, workbench). Build a fresh
  PR candidate, compare it with the tested ZIP before carrying forward the API evidence, and
  repeat G3/G5 on the replacement candidate. No release gate was marked passed by this dev run.

### Replacement qualification on `887dc0f` — 2026-12-11

- Run `48708153917`: 13/13 successful on PR head `75d7b6081e0dc227d4142d9371dc7a0a2688a2b1`.
  Verified the downloaded bundle and GitHub's tested commit `887dc0f76b2bee43175600952467f54209f6f4ab`,
  tree `805939be8c30c0c7f190c10fc18c42ab665d27fe`, and its parent. Rebuilt the ZIP byte-identically
  outside CI on Linux x86_64 / Python 3.13.13. Fresh candidate preflight passed, including an offline
  install and local validation of all nine inputs. ZIP SHA-256:
  `51a3e3fe17d65a584928665f8995d870b32b7b2dcca0b95f08e4c7a7cc70d726`.
- Compared that exact CI ZIP against the live-tested dev ZIP recorded above: `provenance_only`,
  no requalification indicated between those two builds. Only `MANIFEST.json` and `SHA256SUMS`
  differ. G6/G7 carry forward to `887dc0f`; no paid calls or key checks were made. PR #1's
  replacement announcement is comment `7609255814`.
- **G3/G4:** Cline in VS Code, Linux x86_64, Python 3.13.13; installed candidate CLI, same nine
  inputs, same reviewer and grant, zero owner interventions. Baseline `run-20261211T040036Z-212f69`
  and skill `run-20261211T040036Z-ba424f` both succeeded in two turns, with four dispatches and no
  repairs each. Final `advance`, `result` and bare `audit-quotes` exited 0 in both jobs. Baseline:
  zero detected quotes; skill: three normalised matches, zero unmatched. Matching confirms the
  quoted text was delivered; relevance was reviewed separately.
- **G5:** Lost request `run-20261211T040036Z-0f75aa` resumed via `show` (exit 0) and succeeded.
  Duplicate reply `run-20261211T040036Z-15952a` exited 0 with no added dispatch and then succeeded.
  Both jobs had four dispatches, three normalised quotes and zero unmatched. In
  `run-20261211T040036Z-4b7845`, `stop` exited 0, late `advance` exited 3, and cancelled `result`
  exited 1; dispatch count stayed at four. Unfinished `result` exited 0 and reported `waiting`
  without changing any job-file digest in `run-20261211T040424Z-867f87` (zero dispatches).
  Zero owner interventions. Lost-request recovery simulated loss of the request output, not a
  host restart or a mid-dispatch crash.
- **G9:** Shipped `collect` exited 0 over four successful self jobs and the carried-forward API
  pair. It confirmed matching reviewer, tools, output contract and limits between paired runs,
  and skill instructions only when selected. Shipped `check` exited 0 (`G6: PASS`). Combined
  report SHA-256: `71a2f1d4fe9c98345326b6760d6c02e83f2961c708b80bee454e83b0b8bf5f4c`.
  Raw job directories, reports and paper excerpts remain private.
- **B1 branch protection:** GitHub confirms active ruleset `29254523` protects only `main`.
  It requires a PR and all 13 release checks, blocks force pushes and deletion, and has no
  bypass actors. It requires zero review approvals for the single-maintainer repository.
  The former deployment environment requirement is superseded. G10–G12 are not complete.
