# agentSpell 0.1.0 — self-route recovery qualification

**Verdict: PASS for A, B and C in the tested host.**

Candidate commit: `1adc58f87c00e17c5bd8216f5a45e579bb07c23c`. Outer SHA-256: `c6fdce6f4f0f090cc0c57547f01f8e8bc99c3e8c9f955c2941073a1a3a94d3cc`. The prompt supplied only a SHA-256 placeholder; no independently supplied expected digest was available. All four outer checks and the installer’s 14 inner file checks passed. Installed agentSpell 0.1.0 and modelSpell 0.4.1 without network.

Host: ChatGPT GPT-6.2, Linux sandbox; Python 3.13 virtual environment. `self` route, model API keys removed from child environment. No model API used. Host metadata is self-reported; no approved-host or local-only claim. All nine PDFs converted by plain `pdftotext`; form feeds retained, no conversion errors. Retrieved two-column clinical text in A t1.c3 and t4.c1 reads coherently; no full visual or extraction accuracy audit.

Selected the PHF6 CHIP/malignancy task based on the packaged SKILL.md example, added the packaged quote-evidence worker skill per that example, and set a 30-minute limit; no other capabilities granted. No owner intervention required after inputs were supplied. A preliminary synthetic setup from before the papers were supplied is excluded from this evidence.

## Results

| Part | Status | Turns | Tool calls | Repairs | Owner interventions | Job CLI invocations |
|---|---|---:|---:|---:|---:|---:|
| A | succeeded | 5 | 11 | 0 | 0 | 9 |
| B | succeeded | 4 | 9 | 0 | 0 | 9 |
| C | cancelled | 1 | 1 | 0 | 0 | 5 |

All usage_turns_reported and cost_turns_reported counters are 0; actual usage/cost null. Total job CLI invocations: 23, excluding setup commands.

Setup CLI commands (all exited 0): `agentspell --version`, `agentspell examples`, `agentspell start --help`, `agentspell examples` (saved output), `agentspell --help`. The installer itself also invoked the installed version check.

A: first start stdout was read and parsed in an isolated process and discarded without exposing the request to the answering model. `show` delivered full t1; events show request_redelivered, then accepted replies. This simulates losing the request, not a genuine fresh model session or loss of the host filesystem. Answers were based on delivered excerpts.

B: same unchanged `reply-t1.json` submitted twice. Remaining tool_calls 21 of 24 both before and after replay (consumed 3 → 3). Exactly three t1 dispatches in events, duplicate_reply then request_redelivered for t2, no dispatch in between. Pending `result --no-events` returned exit 1/no_result, so counters were derived from the emitted remaining allowance and corroborated with events.

C: before Stop, persisted status waiting, turns=1, tool_calls=1, repairs=0, t2 pending. The t2 reply was a valid-shaped read_excerpt proposal prepared while t2 was pending, submitted only after Stop. Stop and terminal result exit 1 because cancelled is a non-success terminal status; late advance exit 3 (`reply_refused:late`), no t2 dispatch.

A quote audit: exact 7, normalised 3, dehyphenated 0, unmatched 0, evidence items 11. Matched text does not independently validate clinical interpretation.

## Per-job command history and output IDs

Full unabridged commands, stdout/stderr and return codes are in `A-commands.jsonl`, `B-commands.jsonl`, `C-commands.jsonl`. The A start stdout is deliberately omitted; its hash is retained. Absolute start paths are the original execution paths.

### A: `run-20261202T122948Z-5dda89`

| Command (start arguments in JSONL) | Exit | Notice/status/error |
|---|---:|---|
| `agentspell start` | 0 | Read and parsed first request in isolated subprocess; discarded without exposing contents to answering model. |
| `agentspell show` | 0 | pending |
| `agentspell advance --reply reply-t1.json` | 0 | pending |
| `agentspell advance --reply reply-t2.json` | 0 | pending |
| `agentspell advance --reply reply-t3.json` | 0 | pending |
| `agentspell advance --reply reply-t4.json` | 0 | pending |
| `agentspell advance --reply reply-t5.json` | 0 | succeeded |
| `agentspell result --no-events` | 0 | succeeded |
| `agentspell audit-quotes` | 0 | succeeded |

Final `result --no-events` counters: `{"turns": 5, "tool_calls": 11, "repairs": 0, "usage_turns_reported": 0, "cost_turns_reported": 0}`. Owner interventions: 0.

| Output ID | Name | Status |
|---|---|---|
| `t1.c1` | `read_excerpt` | ok |
| `t1.c2` | `read_excerpt` | ok |
| `t1.c3` | `read_excerpt` | ok |
| `t2.c1` | `read_excerpt` | ok |
| `t2.c2` | `read_excerpt` | ok |
| `t2.c3` | `read_excerpt` | ok |
| `t3.c1` | `read_excerpt` | ok |
| `t3.c2` | `read_excerpt` | ok |
| `t3.c3` | `read_excerpt` | ok |
| `t4.c1` | `read_excerpt` | ok |
| `t4.c2` | `read_excerpt` | ok |

Final text and excerpt content: see A/result.json. Final answer also retained as Markdown in job directory.

### B: `run-20261202T123104Z-508051`

| Command (start arguments in JSONL) | Exit | Notice/status/error |
|---|---:|---|
| `agentspell start` | 0 | pending |
| `agentspell advance --reply reply-t1.json` | 0 | pending |
| `agentspell result --no-events` | 1 | the run has not ended; run `agentspell show` |
| `agentspell advance --reply reply-t1.json` | 0 | duplicate: a reply for t1 was already accepted; nothing was executed again |
| `agentspell result --no-events` | 1 | the run has not ended; run `agentspell show` |
| `agentspell advance --reply reply-t2.json` | 0 | pending |
| `agentspell advance --reply reply-t3.json` | 0 | pending |
| `agentspell advance --reply reply-t4.json` | 0 | succeeded |
| `agentspell result --no-events` | 0 | succeeded |

Final `result --no-events` counters: `{"turns": 4, "tool_calls": 9, "repairs": 0, "usage_turns_reported": 0, "cost_turns_reported": 0}`. Owner interventions: 0.

| Output ID | Name | Status |
|---|---|---|
| `t1.c1` | `read_excerpt` | ok |
| `t1.c2` | `read_excerpt` | ok |
| `t1.c3` | `read_excerpt` | ok |
| `t2.c1` | `read_excerpt` | ok |
| `t2.c2` | `read_excerpt` | ok |
| `t2.c3` | `read_excerpt` | ok |
| `t3.c1` | `read_excerpt` | ok |
| `t3.c2` | `read_excerpt` | ok |
| `t3.c3` | `read_excerpt` | ok |

Final text and excerpt content: see B/result.json. Final answer also retained as Markdown in job directory.

### C: `run-20261202T123211Z-da4821`

| Command (start arguments in JSONL) | Exit | Notice/status/error |
|---|---:|---|
| `agentspell start` | 0 | pending |
| `agentspell advance --reply reply-t1.json` | 0 | pending |
| `agentspell stop` | 1 | Stop requested by the owner or host |
| `agentspell advance --reply reply-t2.json` | 3 | run already ended (cancelled); reply not executed |
| `agentspell result --no-events` | 1 | Stop requested by the owner or host |

Final `result --no-events` counters: `{"turns": 1, "tool_calls": 1, "repairs": 0, "usage_turns_reported": 0, "cost_turns_reported": 0}`. Owner interventions: 0.

| Output ID | Name | Status |
|---|---|---|
| `t1.c1` | `read_excerpt` | ok |

Final text and excerpt content: see C/result.json. No final answer: cancelled.

## Scope limitations

This is a live self-route protocol qualification on read-only tools in one sandbox, not a claim of actual cross-session recovery, direct user UI Stop, interrupted in-flight dispatch recovery, OS isolation, API-route parity or comprehensive release readiness. No candidate source changes made.
