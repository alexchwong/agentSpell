# Developer guide

Plan: `docs/agentSpell_development_plan_v1.4.md`. Progress: `docs/STATUS.md`. Assistant rules: `AGENTS.md`.

## Quick start

```bash
python3 -m venv .venv && . .venv/bin/activate
python -m pip install pytest
python -m pip install --no-index --find-links <dir-with-modelspell-wheel> -e .   # or let pip fetch modelSpell (below)
python -m pytest                                  # deterministic suite, no network, no credentials
python scripts/build_release.py --kind dev --smoke   # wheel + offline ZIP + clean install check
```

`pip install -e .` needs no build requirements: `pyproject.toml` points at the standard-library
backend in `_build/agentspell_build.py`. Package metadata (summary, dependency pin, console
script) is defined there; the version is `agentspell/_version.py`.

## The modelSpell pin

`release/modelspell.lock.json` records the exact upstream wheel URL and SHA-256 (checked against
the modelSpell release notes). The backend's `DEPENDENCIES` must name the same version
(`tests/test_build.py` enforces this). The release builder refuses a wheel whose digest differs.
Developer install of the pinned dependency:

```bash
pip install "modelSpell @ https://github.com/alexchwong/modelSpell/releases/download/v0.4.1/modelspell-0.4.1-py3-none-any.whl#sha256=53c6ae74d758c0ae25fa52ace5c334424a6e52a85725f0f85bb7b4c4f4bec68c"
```

## Release ZIP

`scripts/build_release.py --kind {dev,candidate,final}` writes to `dist/`:

- `agentspell-<version>-<shortsha>.zip` — one `agentspell/` directory: `SKILL.md` (operator
  skill for coding-assistant hosts), `install.py`, `README.md`, examples, `LICENSE`,
  `licenses/modelSpell-LICENSE`, `wheels/` (agentSpell and modelSpell), `MANIFEST.json`
  (versions, pins, source commit/tree/ref, per-file SHA-256) and `SHA256SUMS`.
- the two wheels, `MANIFEST.json` and an outer `SHA256SUMS`.

`--smoke` extracts the ZIP to a temporary directory, runs `install.py` into a fresh venv with
`PIP_NO_INDEX=1`, imports the package from a separate project and runs the CLI.
`scripts/check_artifact.py ZIP [--expect-commit SHA]` re-verifies layout, checksums, the
modelSpell digest, a clean source tree and the absence of credential-like strings.

## GitHub flow

| Workflow | Trigger | Does |
|---|---|---|
| `ci.yml` | push to `devel` | pytest on Linux/macOS × Python 3.10–3.13; package smoke on Linux |
| `pr-release-checks.yml` | PR into `main` | tests, candidate ZIP build + smoke + artifact check, install matrix; uploads `agentSpell-candidate-pr<N>-<sha>` |
| `main-package.yml` | push to `main` | tests, final ZIP from the event SHA + smoke + check; uploads `agentSpell-main-<sha>` |

No workflow tags or publishes. Assistants never push to or merge into `main`.

## Code map

| Module | Role |
|---|---|
| `agent.py`, `skills.py` | `AGENT.md` (fenced JSON metadata) and worker `SKILL.md` (declarative frontmatter subset) loaders |
| `documents.py`, `capabilities.py`, `schema.py` | evidence, host capabilities (+ built-in `read_excerpt`), JSON Schema subset |
| `prepare.py` | preflight shared by Python, CLI and (later) the workbench: eligibility = agent requests ∩ host grants, minus `local_only` withholding; skill prerequisites |
| `engine.py` | the one runner: turn budget, tool-batch rules, repair, Stop, deadline, results |
| `api_route.py` | modelSpell adapter and blocking `run()` |
| `selfroute.py`, `cli.py` | self route job directory, atomic reply claims, views, recovery; `agentspell` CLI |
| `ui.py`, `resources/ui/index.html` | browser workbench (`agentspell ui`, or `python ui.py` in an extracted release): standard library, 127.0.0.1 only, session token + loopback Host check, strict CSP; calls the same preflight and runner |
| `audit.py` | `agentspell audit-quotes`: exact / normalised / dehyphenated / unmatched quote matching against delivered evidence |
| `release_root/SKILL.md` | operator skill shipped at the ZIP root for coding-assistant hosts |

## Tests

`python -m pytest` (no network, no credentials):

- `test_definitions.py` — loaders, unsupported forms, ordered skills, duplicates, prerequisites, prose cannot grant tools.
- `test_api_route.py` — modelSpell route against a scripted `openai_compat` server: two calls in one turn, recoverable errors, oversized batch, `CapabilityError` vs unexpected exception, truncation, limits, Stop, JSON contract, `local_only`, harness.
- `test_self_route.py` — self exchange: IDs, duplicates, stale/wrong-run/late replies, Stop, resume, scoped large content, snapshots, locality, deadline, concurrent claims, crash after dispatch intent and after claim (real subprocesses), CLI stdin/file.
- `test_ui.py` — workbench auth and Host checks, uploads, preflight errors, API run, edited agent provenance, Stop, self pending turn and pasted reply, credential-free report.
- `test_audit_and_meta.py` — quote audit classes, excerpt match counts and page locators, parenthesised labels.
- `test_build.py` — wheel contents, reproducibility, pin, installer checksum refusal, operator skill frontmatter.

## Verification commands

```bash
python -m pytest                                                     # deterministic suite (CI)
python scripts/build_release.py --kind dev --smoke                   # wheel + ZIP + clean offline install
python scripts/check_artifact.py dist/agentspell-*.zip --expect-commit "$(git rev-parse HEAD)"
OPENROUTER_API_KEY=... python scripts/qualify.py api --model <author/slug> --provider <slug> --out qual/api-1 papers/*.txt
python scripts/qualify.py collect --pytest --label "<candidate>" --job qual/api-1/noskill --job qual/api-1/skill \
    --job <self-noskill-job> --job <self-skill-job> --out qual/report.json   # one JSON report
agentspell audit-quotes --job <job-dir>                              # quote audit for one run
```

`--endpoint lmstudio --base-url http://127.0.0.1:1234/v1` runs the same API trial on a local model
when one is available. A failed attempt stays recorded; rerun into a new `--out` directory.
