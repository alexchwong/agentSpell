# agentSpell 0.1.0 — PHF6 self-route candidate acceptance and builder handover

**Date:** 2 December 2026  
**Disposition:** Functional trial passed; one confirmed CLI defect to correct before release.  
**Scope:** Installed candidate, self handoff, reviewer agent, optional worker skill and quote audit. This is not a general release certification.

## 1. Executive conclusion

Both real PHF6 literature-review jobs completed through the installed agentSpell CLI without owner intervention or an external model API. Adding the `quote-evidence` skill changed the reviewer's behaviour as intended: all eight findings were supported by direct quotations, compared with none in the baseline. All 16 quotations matched delivered evidence and were independently located in the original PDF text. Both jobs required three model turns and 15 tool calls.

The main architectural proposition is demonstrated for this task: the active host assistant can supply model replies through `self`, while the standalone agentSpell runtime manages the job, executes granted capabilities, records evidence and returns the report. A small declarative worker skill can change the output behaviour without changing the agent definition or runtime.

**Recommended builder action:** correct the default `audit-quotes` path resolution, add focused regression coverage, and rebuild the candidate. Preserve the working agent, skill and self protocol. No architectural expansion is justified by this trial.

## 2. Candidate and execution provenance

| Item | Recorded value |
|---|---|
| Candidate | `agentspell-0.1.0-99223de.zip` |
| ZIP SHA-256 | `53b059432066346da91aaeb5da7e7b39db5495340f7d2db49ab4c155271de907` — matches owner-supplied digest; rechecked for this handover |
| Source commit | `99223defa48209cd052b70af6d42a5b3997acb75` |
| Source tree | `52938334f36662968cf9c0b23b726f589b1369f1` |
| Installation | Offline, isolated virtual environment; 13/13 bundled file checksums passed |
| Installed packages | agentSpell 0.1.0; modelSpell 0.4.1 |
| Host | ChatGPT GPT-6.2, conversation sandbox; not a separate ChatGPT Work instance |
| Route | `self`; no external model API; locality unrestricted; host recorded as unapproved |
| Reviewer | `reviewer`, revision `1` |
| Agent SHA-256 | `7dd0f3e05c8ab49e6911934f9c4c9eb63b17739d02323ed0ebba1b3261acc87c` |
| Worker skill | `quote-evidence` (run B only) |
| Skill SHA-256 | `52a4b6cb6e128f3cdab208e5922ca6ab1e1df9bdf24e9c35105984cc2f227eca` |

Commit and tree identities are from the candidate manifest, not independently verified against GitHub. No candidate source or repository was modified. No provider token or cost telemetry was available.

## 3. Test design and actual execution

**Task:** `Discuss the role of PHF6 in clonal haematopoiesis (CHIP).`

Nine owner-supplied scientific PDFs were converted to UTF-8 text using default `pdftotext`, retaining page breaks. The same nine documents, agent, task, limits and `read_excerpt` grant were used in both runs. Source PDF and text hashes are recorded in `source_manifest.json`.

- Run A: reviewer alone. Run ID `run-20261202T054049Z-6a4190`.
- Run B: reviewer with the packaged `quote-evidence/SKILL.md`. Run ID `run-20261202T054201Z-586d62`.

The skill instructs the reviewer to quote a short supporting passage for each finding, identify the source, and disclose insufficient evidence.

The host started each job, read the runtime request, supplied a correlated reply file, and invoked `advance` for every model turn. Turn 1 requested nine excerpts; turn 2 requested six more; turn 3 submitted the final report. The runtime validated replies and dispatched the tools. No internal runtime state was manually altered.

For the paired comparison, the host deliberately reused both retrieval query batches. All 15 argument/status/content tuples were identical between the jobs. One search for `median overall survival` returned no match with status `ok`; other excerpts supplied the relevant survival information. This is a controlled retrieval comparison, not a test of independent autonomous evidence selection.

### Reproduction outline

Use the installed executable and packaged example paths. The following command notation uses placeholders for actual absolute paths; substitute the nine extracted text files. Each `--document` is a separate argument.

```text
agentspell start --agent <reviewer/AGENT.md> --task "Discuss the role of PHF6 in clonal haematopoiesis (CHIP)." --grant read_excerpt --host "ChatGPT GPT-6.2 (conversation sandbox)" --job-dir <job-directory> --document <text-file-1> ... --document <text-file-9>
```

For run B append `--skill <quote-evidence/SKILL.md>`. From each job directory, the host drives each outstanding request using `agentspell advance --reply reply.json` after writing the requested correlated response. At completion use `agentspell result --no-events` and `agentspell audit-quotes --result result.json` (workaround for the defect below).

The evidence archive contains the exact command arguments and execution logs, rather than relying on this abbreviated outline. There were 14 trial CLI invocations: eight start/advance, two result, two failed bare audits and two explicit-result audits. Five additional diagnostic/discovery invocations and the installer's version check bring the recorded total to 20.

## 4. Acceptance evidence

| Measure | A: without skill | B: with skill |
|---|---:|---:|
| Runtime status | succeeded | succeeded |
| Input documents | 9 | 9 |
| Model turns | 3 | 3 |
| Tool calls | 15 | 15 |
| Repairs | 0 | 0 |
| Numbered findings | 8 | 8 |
| Findings with quotations | 0/8 | 8/8 |
| Exact quotation matches | 0 | 8 |
| Normalised matches | 0 | 8 |
| Dehyphenated matches | 0 | 0 |
| Unmatched quotations | 0 | 0 |
| Independently located in original PDF text | N/A | 16/16 |
| Owner interventions | 0 | 0 |

The baseline is not a failed review: it provides scientific findings and source/page references, but no direct quotations. Its zero-unmatched result is vacuous. The skill-enabled report adds short auditable quotations while retaining the central conclusions, including the distinction between mechanistic evidence of stem-cell fitness and the absence of a quantified human CHIP progression risk in the supplied corpus.

The observed improvement is in quotation coverage and textual traceability, not proven scientific accuracy. Equal model-turn and tool-call counts do not demonstrate equal token usage, time or cost.

## 5. Confirmed defect — bare `audit-quotes` fails in a completed job directory

**Priority:** Release-candidate usability fix. The documented normal host workflow fails at its final evidence-audit command; both runs were recoverable.

### Observed behaviour

The packaged top-level `SKILL.md`, section 6, instructs the host to run `agentspell audit-quotes` after completion. CLI help describes `--job` as defaulting to the current directory. From each finished job directory, with `result.json` present:

```text
agentspell audit-quotes
```

Actual exit code: `2`. Actual JSON error:

```json
{"error":{"kind":"FileNotFoundError","message":"no result.json: pass a finished job directory or --result FILE"}}
```

Expected: exit 0 and an audit of the current job. The following worked for both jobs:

```text
agentspell audit-quotes --result result.json
```

An explicit absolute `--job` also worked for the skill run. Original errors are preserved in the trace archives.

### Root cause verified against the shipped wheel

`agentspell/cli.py`, lines 176–179:

```python
def cmd_audit_quotes(args) -> int:
    from .audit import audit_job
    _emit(audit_job(args.job if args.job or not args.result else None, args.result))
    return 0
```

With neither argument supplied, `args.job` and `args.result` are both `None`. The handler passes `None` for both. In `agentspell/audit.py`, lines 95–99, `audit_job` consequently resolves neither a job directory nor a result file and raises `FileNotFoundError`. This is not missing output, a bad model reply or an installation problem.

### Proposed minimal fix (not implemented)

Resolve the current directory only when neither explicit selector was supplied. Preserve explicit `--job` and standalone `--result` behaviour. For example, in the CLI handler:

```python
job = args.job
if job is None and args.result is None:
    job = "."
_emit(audit_job(job, args.result))
```

The builder should verify this against the current development source before applying it. Do not change the public audit matching rules or result schema for this fix. The existing `evidence_from` implementation reads inline-document evidence when a job directory is supplied; retain that behaviour. A standalone `--result` does not implicitly supply job snapshots, so it must not be assumed equivalent for every inline-document audit.

### Regression acceptance criteria

1. Bare `audit-quotes` from a finished job directory succeeds and agrees with `--job` for the same job, including inline evidence if present.
2. Explicit `--job` works from another directory; explicit `--result` continues to support standalone results.
3. Missing result or wrong working directory returns a clear error and nonzero exit; no successful empty audit is fabricated.
4. A genuine zero-quotation report retains zero counts; a report containing unmatched quotations retains the unmatched count.
5. Rebuild the distributable ZIP and test the installed CLI, not only the source checkout. Confirm the top-level skill instructions and help match its actual behaviour.

These are proposed builder checks, not tests already passed against a corrected build.

## 6. Evidence package for the builder

Supply `PHF6_agentspell_paired_trial.zip` alongside this handover. It contains:

| File | Purpose |
|---|---|
| `PHF6_trial_summary.md.txt` | Original trial summary and limitations |
| `PHF6_without_skill_report.md.txt` / `PHF6_with_skill_report.md.txt` | Unmodified final reports |
| `PHF6_without_skill_quote_audit.json` / `PHF6_with_skill_quote_audit.json` | Native audit outputs |
| `PHF6_without_skill_trace.zip` / `PHF6_with_skill_trace.zip` | Job manifests, requests, replies, dispatch records, snapshots, state, results, events, error and independent PDF checks |
| `install.log`, `invocations.jsonl`, `drive.py` | Installation and actual invocation record; host-side CLI driver |
| `source_manifest.json`, `MANIFEST.json` | Input and candidate provenance |

The trace archives contain full extracted source texts and delivered excerpts. Treat them as owner-supplied research material; do not publish them or commit them to the public repository without separate authorisation.

## 7. Limitations and release recommendation

- This was one genuine owner-directed task, with one run per condition, driven by the same assistant in the same conversation. It was not blinded, independent or replicated. Retrieval was deliberately held constant by the host.
- The independent PDF check verified textual location after Unicode/whitespace normalisation. It was not a comprehensive semantic, scientific or visual audit. Text matching cannot establish whether the quoted passage entails the complete associated claim.
- The test proves the text-input path following host-side PDF extraction; it does not prove native PDF ingestion.
- It does not qualify `--local-only`, approved-host enforcement, separate Work installation, API/self parity, other models, UI operation, repair paths, or security boundaries. The host used unrestricted locality.
- No new dependencies, architecture changes, Git operations or release publication are authorised by this handover. The proposed patch and regression criteria are recommendations; the candidate remains unchanged.

**Recommendation:** accept the observed self-route and worker-skill functionality for this candidate. Fix the confirmed CLI defect and verify the rebuilt installed artifact before declaring this trial closed. Keep the broader release decision with the owner; do not represent this single paired trial as general model-quality superiority or full release qualification.
