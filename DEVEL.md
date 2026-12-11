# Coding-agent development and maintenance directives

This file is the single source of rules for agents and maintainers. `AGENTS.md`, `CLAUDE.md` and
`.clinerules` point here. The design contract is `docs/agentSpell_development_plan_v1.4.md`;
milestone and release-gate state is `docs/STATUS.md`. If code and plan disagree, the plan wins
unless `docs/STATUS.md` records an owner decision.

## Quick start

```bash
python3 -m venv .venv && . .venv/bin/activate
python scripts/build_release.py --kind dev --smoke    # verified dependency wheel + ZIP + smoke
python -m pip install --no-index --find-links dist -e .
python -m pip install pytest
python -m pytest                                      # offline: no network, no credentials
```

The editable install uses agentSpell's dependency pin to select the modelSpell wheel from `dist/`.
The release builder fetches and verifies that wheel using `release/modelspell.lock.json` before
placing it there. Work only in `.venv`; run `python -m pytest`, never bare `pytest`.
`pip install -e .` needs no build requirements: `pyproject.toml` points at the standard-library
backend `_build/agentspell_build.py`, which defines the package metadata (summary, dependency pin,
console script). `agentspell/_version.py` is the only version source.

## Documentation ownership and placement

| Document | Put here | Keep out |
|---|---|---|
| `README.md` | Installation, Python/CLI/self/workbench use, definition formats, capabilities, results, limits, locality, current limitations. | Agent policy, release procedure, trial results. |
| `DEVEL.md` | Directives for agents and maintainers, commands, tests, release gates and workflows. | User instructions, dated evidence. |
| `NEWS.md` | User-visible changes per version. | Tests, tooling, CI, docs, trial narratives. |
| `docs/STATUS.md` | Milestones, release gates with observed evidence, trials, open owner decisions. | Rules (they live here). |
| `docs/trials/` | Owner trial assessments and handovers as received. | Trace archives, extracted paper text, credentials. |
| `release_root/SKILL.md`, `release_root/README.md` | Operator skill and release README shipped at the ZIP root. | Maintainer procedure. |

Update the owning document in the same change as the behaviour, layout, commands or tests it
describes. Merge with existing coverage instead of copying it. Do not add `HANDOVER.md`,
`PROPOSAL.md` or similar files.

## Standing directives

1. **Branches.** Develop on `devel` (or a task branch merged into `devel`). Never push to `main`,
   merge into `main`, tag, or publish: those are owner approvals. Open the `devel` → `main` PR only
   when the owner asks. One assistant at a time on `devel`; hand off through committed
   `docs/STATUS.md` and the Git tree, not chat history.
2. **Commits.** Scoped and tested. State in the message that the assistant acts on behalf of
   alexchwong. Never commit `.venv/`, `dist/`, credentials, trace archives or owner research text.
3. **Dependencies.** modelSpell (pinned wheel; URL and SHA-256 in `release/modelspell.lock.json`,
   version also in the backend's `DEPENDENCIES`, enforced by `tests/test_build.py`) is the only
   runtime dependency. Standard library otherwise, including the installer and workbench.
   pytest is dev-only. A new dependency needs an owner decision.
4. **One runner.** Python, CLI and workbench build every run through `prepare.py` and execute it
   through `engine.Job`. Never add a second loop, loader or preflight.
5. **Authority stays in Python.** Eligible tools = agent requests ∩ host grants, minus `local_only`
   withholding. Agent and skill files cannot grant tools, set capability scope, or cause fetching,
   installation or execution. An unclean or malformed turn dispatches nothing.
6. **Never replay uncertain effects.** Write a dispatch intent before invoking a callable; an
   intent without an outcome after restart, or any non-`CapabilityError` exception after
   invocation, is uncertain and ends the batch. Self replies are claimed with `O_EXCL`.
7. **Contracts are versioned.** `agentspell.agent/1`, the worker-skill subset, `agentspell.job/1`,
   `agentspell.self.request/1`, `agentspell.result/1`, `agentspell.release/1`. A change to one needs
   a NEWS entry and a migration note.
8. **Secrets.** Never log, print, persist or export credentials. Reports, job directories,
   manifests and artifacts must stay credential-free (`scripts/check_artifact.py` scans for them).
9. **Checks.** Run the required commands before committing. Never weaken a check to obtain a pass
   or describe an unrun check as passed. Record platform and Python version with observations.
10. **Live tests.** Testing has two categories: offline (CI, scripted servers, synthetic fixtures)
    and live (owner hosts and credentials). Never add live calls to CI. Never run paid tests
    without the owner's authorisation. Reuse owner-confirmed live results for an unchanged
    package payload (`scripts/compare_artifacts.py` decides).
11. **Version bumps** only when the owner asks, and before changed shipped files reach `main` under
    an already published version.

## Code map

| Module | Role |
|---|---|
| `agent.py`, `skills.py` | `AGENT.md` (fenced JSON metadata) and worker `SKILL.md` (declarative frontmatter subset) loaders |
| `documents.py`, `capabilities.py`, `schema.py` | evidence, host capabilities, `ToolResult`, built-in `read_excerpt`, JSON Schema subset |
| `prepare.py` | the shared preflight |
| `engine.py` | the one runner: turn budget, tool-batch rules, repair, Stop, deadline, results |
| `api_route.py` | modelSpell adapter and blocking `run()` |
| `selfroute.py`, `cli.py` | self job directory, atomic reply claims, views, recovery; `agentspell` CLI |
| `ui.py`, `resources/ui/index.html` | workbench: standard library, 127.0.0.1 only, session token + loopback Host check, strict CSP |
| `audit.py` | `audit-quotes`: exact / normalised / dehyphenated / unmatched against delivered evidence |
| `resources/` | generic agent, example reviewer, quote-evidence skill, `harness.py`, workbench page |
| `release_root/` | ZIP-root `SKILL.md`, `README.md`, `install.py`, `ui.py` |
| `scripts/` | `build_release.py`, `check_artifact.py`, `compare_artifacts.py`, `qualify.py` (shipped as `tools/qualify.py`), `make_owner_guide.py` (regenerates `docs/owner_release_guide.pdf`; needs reportlab, dev only) |

## Tests

`python -m pytest` (offline):

- `test_definitions.py`: loaders, unsupported forms, ordered skills, duplicates, prerequisites, prose cannot grant tools.
- `test_api_route.py`: modelSpell route against a scripted `openai_compat` server: two calls per turn, recoverable errors, oversized batch, `CapabilityError` vs unexpected exception, truncation, limits, Stop, JSON contract, `local_only`, harness.
- `test_self_route.py`: IDs, duplicates, stale/wrong-run/late replies, Stop, resume, scoped large content, snapshots, locality, deadline, concurrent claims, crash after dispatch intent and after claim (real subprocesses), CLI stdin/file.
- `test_audit_and_meta.py`: quote audit classes, `audit-quotes` resolution and errors, excerpt match counts and page locators, permissive labels.
- `test_ui.py`: workbench auth, uploads, preflight errors, API run, edited-agent provenance, Stop, self pending turn, credential-free report.
- `test_qualify.py`: paired API trial and aggregation.
- `test_build.py`: wheel contents, reproducibility, pin, installer checksum refusal, operator skill frontmatter.

Add tests for functional changes and boundary regressions, not for documentation wording.

## Environment and required commands

```bash
python -m pytest                                                        # before every commit
python scripts/build_release.py --kind dev --smoke                      # packaging or release_root changes
python scripts/check_artifact.py dist/agentspell-*.zip --expect-commit "$(git rev-parse HEAD)"
python scripts/compare_artifacts.py OLD.zip NEW.zip                     # does a new candidate need requalification?
```

Live qualification (owner; from an extracted release, `tools/qualify.py` beside `install.py`):

```bash
agentspell/.venv/bin/python agentspell/tools/qualify.py models                # tool-capable models, prices
agentspell/.venv/bin/python agentspell/tools/qualify.py providers <author/slug> # providers with tool support
OPENROUTER_API_KEY=... agentspell/.venv/bin/python agentspell/tools/qualify.py api \
    --model <author/slug> --provider <slug> --out qual/api-1 papers/*.txt
agentspell/.venv/bin/python agentspell/tools/qualify.py collect --label "<candidate sha>" \
    --job qual/api-1/noskill --job qual/api-1/skill --job <self jobs...> --out qual/report.json
agentspell/.venv/bin/python agentspell/tools/qualify.py check qual/report.json   # G6 PASS / NOT PASSED
```

`--endpoint lmstudio --base-url http://127.0.0.1:1234/v1` runs the same trial on a local model. A
failed attempt stays recorded; rerun into a new `--out` directory.

### Owner release checks for PR #1 / 0.1.0

`scripts/owner_checks.py` is checkout-only, uses the standard library and read-only `gh`
commands, and is not shipped. Run with Python 3.10+ on Linux, WSL2 or macOS. Use a private
workspace **outside the checkout** and a new `--work` subdirectory per attempt:

```bash
WORK="$HOME/agentspell-owner"
.venv/bin/python scripts/owner_checks.py qualify --work "$WORK/preflight-1"
.venv/bin/python scripts/owner_checks.py audit --work "$WORK/settings-1"
```

`qualify` checks the newest owner-account candidate announcement against the open PR head,
all 13 release jobs, tested commit/tree and ZIP hash; it downloads and installs the exact
candidate offline. You can add `--zip /path/to/inner.zip` to reuse a downloaded ZIP (GitHub
metadata is still checked). Add `--papers /path/to/nine-pdfs` to validate and convert the public
evidence locally with plain `pdftotext`; resolve missing, duplicate or nearly empty inputs before
running the trial. `preflight.json` records provenance and any paper digests, not paper text.

For an **authorized paid trial**, add `--live --model author/slug --provider provider-slug` and
provide `--papers` in a fresh `--work` directory. Choose the tool-capable model/provider and spending
limit beforehand. The driver performs no key-presence or credit check; the actual trial inherits the
shell's exported credential. It runs G6 via the shipped `qualify.py`, then G7 from an empty project
if G6 passes. It does not retry a full paid attempt or change the provider. `qualification.json`
holds statuses, run IDs and quote counts. Treat `evidence/` and `papers/` as private: they can contain
paper excerpts or full text. Preserve failed attempts. Do not commit or upload those directories.
Review quote relevance separately from text matching, combine the verified API summary with the
existing self evidence for G9, and record only summaries and digests in STATUS and the PR. The
driver does not tick gates or edit GitHub.

`audit` produces `settings.json` with visible protection rules and required checks. The owner
merges only after qualification, using a merge commit and keeping `devel`. This is the only
release approval; no deployment environment or manual workflow dispatch is required.

The required `release-qualification` job compares the PR candidate to the digest-pinned
reference in `release/qualification.json`. Changing the package payload requires fresh
qualification and an updated reference. `main-release.yml` consumes the exact merged PR's CI
record and verifies the final artifact before publishing. PR comments are not workflow inputs.
For independent post-merge verification of PR #1, the historical owner driver can compare a
candidate ZIP with the final artifact; the automatic workflow covers the replacement PR.

```bash
.venv/bin/python scripts/owner_checks.py final --work "$WORK/final-1" \
    --qualified-zip "$QUALIFIED_ZIP" --qualified-sha256 "$QUALIFIED_SHA256"
.venv/bin/python scripts/owner_checks.py public --work "$WORK/public-1" \
    --final-report "$WORK/final-1/final.json"
```

`final.json` records the exact `main-package` run ID, merge SHA/tree, candidate tree, asset hashes
and payload verdict. Stop on any failure, including `payload_changed` even if the final workflow is
green. `public.json` confirms the release tag and all five asset hashes against G11. The driver
never merges, dispatches or publishes. A successful preflight is not a live qualification pass.

## Release ZIP

`scripts/build_release.py --kind {dev,candidate,final}` writes `dist/agentspell-<version>-<sha>.zip`
(one `agentspell/` directory: `SKILL.md`, `README.md`, `install.py`, `ui.py`, `tools/qualify.py`,
`examples/`, `LICENSE`, `licenses/`, `wheels/`, `MANIFEST.json`, `SHA256SUMS`), both wheels,
`MANIFEST.json` and an outer `SHA256SUMS`. Zip entries are stored uncompressed with fixed
timestamps and modes, so builds are byte-reproducible across OS and Python versions. `--smoke`
installs the ZIP offline in a fresh venv, imports it from a separate project and drives a short
self job and a bare `audit-quotes` through the installed CLI.

## Release gates

A gate is observed, not inferred, and recorded in `docs/STATUS.md` with candidate SHA, ZIP
digest, host, platform and date. v0.1.0 ships only when, on one candidate: CI and reproducibility
pass; self is qualified without and with the worker skill and through recovery (interrupt and
resume, duplicate, after Stop) on a compatible assistant host with zero owner interventions; the
paired OpenRouter API trial and the developer example pass; the qualification report is
recorded; and the owner merges the qualified PR. The workflow verifies the final artifact before
it publishes automatically. Phone orchestration is optional. See `docs/STATUS.md` for the release
ledger and owner decisions; the second-edition PDF guide describes the superseded manual flow.

## Versioning and releases

| Workflow | Trigger | Does |
|---|---|---|
| `ci.yml` | push to `devel` | pytest on Linux (3.10–3.13) and macOS (3.10, 3.13); package smoke |
| `pr-release-checks.yml` | PR into `main` | tests, candidate smoke, byte-identical rebuild matrix, and required qualification against the pinned reference; uploads candidate and qualification record |
| `main-release.yml` | push to `main` | tests; builds and uploads `agentSpell-main-<sha>` once; checks final payload against the PR candidate bound by the CI record; publishes from those exact files and verifies tag and public assets |

Final artifact checksums can differ from the qualified candidate because the merge commit is
recorded in the manifest; compare payloads with `scripts/compare_artifacts.py` and repeat only
the affected qualification. Never replace a published release; fix defects in a new patch
version.

## NEWS entries

Add user-visible changes under the version heading in `NEWS.md`, newest first. One change per
bullet, at most 20 words, describing what users see. Released sections are immutable. Tests,
tooling, CI and documentation changes need no entry.
