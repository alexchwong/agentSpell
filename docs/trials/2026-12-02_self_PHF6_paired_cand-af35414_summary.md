# agentSpell 0.1.0 candidate — PHF6 paired self trial

- Candidate: af3541403f5565f6351f3d299fd2c8da06bcee5c; tree b5708b678308ee1995b748c298701ecf51ca2d45 (manifest provenance, not independently verified against GitHub).
- Bundled installer verified 13 files and installed agentSpell 0.1.0 and modelSpell 0.4.1 offline in an isolated venv. No source edits or API calls; no repository changes.
- Host: ChatGPT GPT-6.2, Linux sandbox (not separately verified Work mode); Python 3.13 venv. Self route, unrestricted; no local-only claim. No owner intervention.
- Task: Discuss the role of PHF6 in clonal haematopoiesis (CHIP). Adopted verbatim from packaged operator SKILL.md example. Nine uploaded PDFs converted with pdftotext in reading order with page breaks. Same input order and hashes, reviewer revision 1 and grant read_excerpt, default limits. The second run adds only quote-evidence as a worker skill; both use the packaged example definitions.
- Agent digest: 7dd0f3e05c8ab49e6911934f9c4c9eb63b17739d02323ed0ebba1b3261acc87c.
- Skill digest: 52a4b6cb6e128f3cdab208e5922ca6ab1e1df9bdf24e9c35105984cc2f227eca (second run only).
- Each run: start, three advance invocations, result --no-events, audit-quotes (six CLI invocations each); four preliminary CLI invocations (--version, examples, start --help, audit-quotes --help), plus installer internal version check. 16 direct CLI invocations in total (17 counting installer internal check).
- All 14 tool responses compared byte-for-byte and were identical between conditions. Both reports are verbatim CLI result text. No external evidence retrieval for reports.

| Metric | Baseline | Quote-evidence |
|---|---:|---:|
| Status | succeeded | succeeded |
| Turns | 3 | 3 |
| Tool calls | 14 | 14 |
| Repairs | 0 | 0 |
| Exact quotes | 0 | 8 |
| Normalised quotes | 0 | 6 |
| Dehyphenated quotes | 0 | 0 |
| Unmatched quotes | 0 | 0 |
| Findings with explicit quotes | 0/7 | 7/7 |
| Usage/cost | unknown | unknown |

The baseline has no quotation marks around evidence; its zero unmatched count is not a successful test of quote fidelity. Skill-enabled review has 14/14 matched quotes. A lexical audit is not a semantic entailment test. Both reviews reach similar conclusions, and neither provides quantitative human CHIP risk. Matched retrieval is intentional to isolate reporting differences, not a test of independent retrieval strategies. Same assistant/session, sequential, nonblinded, one pair only; no general superiority claim. PDF text conversion may alter ligatures, line breaks, or formatting. Not an independent scientific validation or API-route parity test. The job records and CLI JSON, including delivered excerpts and snapshots, are retained in per-run trace archives.
