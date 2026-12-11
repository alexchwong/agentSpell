# AgentSpell 0.1.0 — Assessment of the PHF6 self-route trial

**Date:** 2 December 2026  
**Build:** development ZIP, commit `393f82a43ad7ff648bb8541e9864be26d9b0125f`  
**Run:** `run-20261202T012927Z-a17b38`  
**Assessment:** 🟩 Functional pass for the demonstrated public-evidence self route; 🟨 broader qualification outstanding.

## 1. Executive assessment

This was a successful and useful demonstration of AgentSpell's central proposition: an existing intelligent host can act as the model for a small standalone agent harness without needing another LLM API key, while the Python runtime manages the turn protocol, tool execution, limits and result records.

I installed the supplied development distribution, selected the packaged reviewer and its quote-evidence skill, and drove the job to completion. The owner did not need to respond between turns. The resulting review answered the scientific question, used all nine supplied documents, distinguished mechanistic evidence from human clinical evidence, and provided a reasonably auditable account of its sources.

The most important result is not the PHF6 answer itself. It is that a simple agent definition and a very short worker skill were sufficient to support a multi-turn evidence-gathering job using the existing ChatGPT assistant as the inference provider. No bespoke PHF6 workflow, additional agent hierarchy or external API was needed.

**Recommendation:** accept this as positive owner-facing evidence for the core 0.1.0 self mechanism. Retain the architecture. Address avoidable installation/input friction and evidence traceability conservatively. Do not expand AgentSpell into a specialised research engine, PDF processing suite or multi-agent orchestrator on the strength of this trial. Do not declare release-wide qualification, API/self parity or privacy assurance from this one successful run.

## 2. Trial configuration and reproducibility

| Item | Observed configuration |
|---|---|
| Distribution | `agentspell-0.1.0-393f82a(3).zip` |
| Installed packages | agentSpell 0.1.0; modelSpell 0.4.1 |
| Installation | Bundled wheels, offline pip installation in an isolated virtual environment |
| Host | ChatGPT GPT-6.2, Linux execution sandbox (recorded host label, not independently attested model identity) |
| Route | `self`; no separate inference API used |
| Agent | Packaged `reviewer`, revision 1 |
| Worker skill | Packaged `quote-evidence` |
| Task | Discuss the role of PHF6 in clonal haematopoiesis (CHIP). |
| Evidence | Nine supplied PDF papers, converted to UTF-8 text before admission |
| Granted capability | `read_excerpt` only, scope `within` |
| Output contract | Plain text, Markdown permitted |
| Local-only | False; host metadata `approved_host=false`, `locality=unrestricted` |
| Limits | 12 model turns, 24 tool calls, 2 repairs, 7,200 seconds, 8,000 characters per tool result |

The scientific question was selected by me from the operator SKILL.md example because the owner did not specify a separate question. The PDFs were staged under author-year labels after conversion. These are operator decisions, not independently selected requirements of the owner or autonomous decisions by the agent.

For this assessment I reopened the actual ZIP, result, report, event stream, requests, replies, job manifest, staged asset snapshots, installer log and error records. I independently verified the 12 listed distribution checksums and all 11 snapshot hashes (agent, skill and nine documents), and confirmed that the distributed report is identical to the accepted final-answer file and result text. The separate trace matches the archived event stream. All four operator reply files match their archived reply counterparts. These are internal consistency checks, not independent authentication of the build or proof of an untampered execution environment.

## 3. 🟩 Functional performance

| Measure | Result | Interpretation |
|---|---:|---|
| Terminal status | `succeeded` | Runtime accepted the final text; no terminal error or partial status |
| Model turns | 4 / 12 | Three retrieval rounds and one final response |
| Tool calls | 20 / 24 | 83% of the configured allowance consumed |
| Calls yielding passages | 18 / 20 | Two searches returned no match, not runtime exceptions |
| Source coverage | 9 / 9 | All nine supplied documents yielded evidence and are cited in the report; not proof of full-text review |
| Repair attempts | 0 / 2 | No invalid replies requiring runtime repair |
| Owner interventions | 0 | Operator handled setup and all model turns |
| Successful run elapsed | 96.339 seconds | From `started` to `finished`; excludes installation, PDF conversion and failed starts |
| Evidence returned | 51,021 characters | Sum of delivered tool-result lengths, including headers and no-match messages |
| Staged corpus | 1,043,136 characters | Sum of recorded source text lengths |
| Tool-result truncations | 0 | None recorded in this run |
| Usage / cost | Unknown / unknown | No self token or charge telemetry; not equivalent to zero economic cost |
| Dispatch journal | 20 intent and 20 done records | Completed journal entries for all calls; recovery after crash was not exercised |

### Turn-by-turn assessment

| Turn | Model action | Calls | Elapsed waiting for reply (approx.) | Assessment |
|---|---|---:|---:|---|
| t1 | Retrieve one initial set of excerpts from every paper | 9 | 12.9 s | Broad, sensible initial coverage |
| t2 | Investigate mutation order, mechanisms, ageing, prognosis and contradictory evidence | 7 | 16.6 s | Follow-up questions responsive to initial findings; one search miss |
| t3 | Clarify direct CHIP evidence, trace cited human literature, revisit malignant transformation | 4 | 10.0 s | Focused gap closure; one search miss |
| t4 | Submit final Markdown report | 0 | 56.7 s | Accepted and persisted without repair |

```text
Owner task + documents
        |
        v
AgentSpell start -> request t1 -> ChatGPT reply (9 calls)
        |                          |
        |<--- runtime executes ----+
        v
Request t2 -> ChatGPT reply (7 calls) -> runtime executes
        |
        v
Request t3 -> ChatGPT reply (4 calls) -> runtime executes
        |
        v
Request t4 -> ChatGPT final text -> runtime accepts
        |
        v
Report + result + trace + dispatch records
```

### What worked particularly well

- **Self is practical, not merely a theoretical adapter.** The assistant can read the turn request, submit the prescribed reply and continue autonomously through multiple rounds. No clipboard or owner-mediated handoff was necessary.
- **Agent and skill are separate.** The actual first request includes the reviewer instructions and the selected quote-evidence procedure. All seven numbered findings in the final report contain supporting quotations. The trial demonstrates that the skill was included and followed; without a no-skill comparison, it cannot establish how much of the quality improvement was attributable to that skill alone.
- **Model-directed tool choice.** The recorded search terms and offsets change across rounds in response to the research problem. The application provides a general retrieval capability rather than a hardcoded PHF6 pipeline.
- **Separation of responsibilities.** The host produced the model replies; the runtime dispatched the granted tool, tracked calls, issued subsequent requests and stored the final result. This is a good boundary for a reusable dependency.
- **Evidence provenance and inspection.** The archived requests, responses, snapshots and dispatch journal make the result substantially more inspectable than an unrecorded sequence of ordinary chat replies. The final text was returned unchanged.
- **Packaging.** The installer log shows successful offline installation with both wheels bundled. This is useful for remote development and avoids requiring the owner to configure a second provider merely to run the self example.

## 4. 🟩 Scientific output assessment

The report is a useful targeted synthesis of the supplied papers. Its principal strength is restraint: it does not convert evidence of enhanced murine stem-cell fitness or adverse prognosis in established AML into a numerical progression estimate for isolated human PHF6-mutant CHIP.

| Scientific aspect | Assessment |
|---|---|
| Answer relevance | Good. Addresses the biological role and clinical uncertainty directly. |
| Source coverage | Good for a targeted review: all nine papers represented. |
| Mechanistic synthesis | Good. Connects self-renewal, ageing, lineage context and cooperation with other drivers. |
| Contradictory evidence | Good. Acknowledges differing cell-cycle findings and contexts in which PHF6 may support rather than suppress leukaemic growth. |
| Clinical inference | Appropriately cautious. Separates CHIP, aplastic anaemia-associated clones, established neoplasia and experimental transformation. |
| Depth of critical appraisal | Partial. Limited systematic assessment of sample sizes, statistical uncertainty, study methods and potential bias. |
| Clinical completeness | Limited by the supplied corpus and selected excerpts. No primary population-based CHIP study was admitted. |
| Citation usability | Good within the run; weaker outside it because references rely on filenames, tool IDs and character offsets rather than conventional bibliographic and page locators. |

The conclusion is scientifically plausible on the evidence inspected: PHF6 loss can confer a stem-cell fitness advantage and contribute to transformation in particular contexts, but the supplied literature does not establish independent absolute progression risk for isolated PHF6-mutant CHIP. Particularly valuable is the explicit treatment of Kubota's myeloid mutation-order findings as a possible counterweight to the assumption that PHF6 must always be an initiating lesion.

The primary human studies cited indirectly by Wendorff were not present as documents. The report correctly identifies this limitation rather than presenting them as independently reviewed primary evidence. It is nevertheless a targeted narrative review, not a systematic review or an independently validated clinical recommendation.

### Quotation audit

I repeated the quote check against the actual 20 archived tool results using Unicode NFKC and whitespace normalisation. The results agree with the original operator audit:

| Measure | Result |
|---|---:|
| Supporting quotations in final report | 13 |
| Direct matches to returned evidence after normalisation | 11 (84.6%) |
| Quotations requiring reconstruction of interleaved columns | 2 (15.4%) |
| Findings with at least one quoted passage | 7 / 7 |

The two exceptions are McRae 2019 (`t1.c5`, phrase about sustained haematopoietic reconstitution) and Kubota 2024 (`t1.c3`, phrase about a secondary rather than founder hit). The source passages support the wording when the right-hand columns are reconstructed; McRae additionally requires joining a line-break hyphen. This is a real traceability weakness, not evidence of invented scientific findings. The PDF-to-text representation makes simple exact matching unreliable.

Importantly, the quote check was performed after execution. **AgentSpell itself did not validate those quotations.** It also did not validate the other substantive claims, verify that each inference followed from its citation, or enforce the presence of the required report sections. The output contract in this job is text, not a structured scientific evidence contract. Runtime success and scientific acceptance are different things.

The assessment is based on the archived excerpts, the report and the original operator audit; I did not independently re-review every full PDF, figure or statistical result in this assessment. No external scientific research was undertaken.

## 5. 🟧 Errors, friction and failure interpretation

| Issue | Severity for this trial | Assessment |
|---|---|---|
| First start failed: `FileNotFoundError` | Low | Operator incorrectly escaped parentheses in the path. Not a demonstrated defect in AgentSpell's file handling. |
| Second start failed: `ValueError` | Medium usability issue | Actual application label restriction rejected a common downloaded filename containing parentheses. Resolved by staging author-year filenames; source PDFs unchanged. |
| Pip cache warning | Low | Cache disabled because of permissions; offline installation completed. No fix required for the successful path. |
| Two unsuccessful excerpt queries | Low | Expected retrieval outcome, reported as `ok` because the search executed. Distinguish successful execution from useful retrieval in diagnostics. |
| Interleaved PDF columns | Medium evidence-quality issue | Preprocessing produces readable but sometimes discontinuous text; affects retrieval and literal quote verification. |
| Text-only final acceptance | Medium assurance limitation | Scientific quality and evidence fidelity are not enforced by the runner. This is a design boundary, not a runtime crash. |

The original error records give these exact startup messages:

```text
[Errno 2] No such file or directory: 'evidence/41375_2024_Article_2340\\(1\\).txt'
document label '41375_2024_Article_2340(1).txt' must be 1-128 letters, digits, '.', '_', '-' or spaces
```

The first two attempts failed before the successful job was started. The third start and all four advance calls completed successfully; all four advance stderr files are empty. There was no terminal runtime failure. The two no-match searches were `Prediction of acute myeloid` in Wendorff 2019 (t2.c6) and `clonal hematopoiesis` in Kubota 2024 (t3.c1). Neither implies the corresponding concept is absent from the original publication.

The owner experience was still one prompt, but the operator had to perform preparation and troubleshooting. The original operator audit records 11 explicit CLI invocations (including inspection commands), plus the installer-internal version check. Four advances were necessary to supply actual model turns. The setup failures should not be hidden when assessing ease of use.

## 6. Architecture assessment against AgentSpell's purpose

| Principle | Trial assessment |
|---|---|
| Small standalone harness | 🟩 Positive: one agent, one skill, one admitted built-in capability. |
| Self as a first-class route | 🟩 Positive on this ChatGPT sandbox host: complete end-to-end job without API key. |
| modelSpell as sole declared application dependency | 🟩 Bundled modelSpell installation observed. This trial does not exercise its configured API inference path. PDF extraction was host-side preparation, not an AgentSpell package dependency demonstrated here. |
| Reusable agent and skill files | 🟩 Positive: separate versioned agent definition and procedure loaded into the run. |
| Embeddability in home-made harnesses | 🟨 CLI protocol appears workable; Python library integration was not exercised. |
| Minimal owner involvement | 🟩 No owner interaction after the initial prompt. Operator effort remains non-trivial. |
| Runtime authority and bounded execution | 🟩 Normal-path tool and turn accounting demonstrated; 🟨 adversarial enforcement, limit exhaustion, recovery and Stop are untested. |
| Equivalent self and API job semantics | 🟨 Not tested: no paired API execution. |
| Installable on ChatGPT Work and comparable hosts | 🟨 This run used a ChatGPT Linux sandbox. Separate Work, Codex and Claude Code host compatibility was not tested. |
| Local-only guarantees | 🟨 Not tested; this was an unrestricted public-evidence run. |

The architecture should remain deliberately small. This job illustrates that useful complexity can reside in the selected agent instructions and the model's decisions rather than in a collection of domain-specific Python pipelines. It does not show that the harness improves reasoning quality over the same host working directly in chat.

## 7. 🟦 Recommended changes (in priority order)

### P1 — Before declaring the self example release-ready

**Make ordinary attachment names work smoothly.** Accept or safely canonicalise common display labels such as filenames containing parentheses, or document and automate the staging convention in the operator skill. Keep path validation, traversal protection, uniqueness and stable source IDs intact. Do not merely loosen all filename restrictions. Preserve the original display name in provenance where feasible. This fixes an observed usability issue.

**Check the self operator skill against the actual CLI contract.** The packaged instructions describe a request `reply` field; the four archived canonical request JSON files instead contain `run_id`, `turn_id`, `instructions`, `messages`, `tools`, `output` and `remaining`, without a `reply` key. The operator was able to use the documented reply examples, but a host relying on that field could be confused. Clarify which view carries the reply schema, or correct the documentation if the field is not exposed. The externalised message handling did work in this run (two request content files were archived for t2).

**Keep the successful run as an acceptance artifact.** Record the exact build, host, task, route, source inventory, terminal status and limitations. Preserve the report, structured result, trace and error record together. Do not convert this into a claim of release-wide qualification.

### P2 — Small improvements worth considering

**Improve the evidence handoff, not the core harness.** Keep PDF extraction host-side. Enhance the operator guidance to prefer column-aware reading order for scientific papers and preserve page locators or explicit source mappings where practical. A user should be able to trace a claim back to the original PDF without reconstructing offsets manually. No new PDF dependency is necessary for AgentSpell itself.

**Distinguish no-match searches from useful tool results.** Retain successful execution status for legitimate empty results, but consider a machine-readable match count or no-match indicator. It would let a calling harness distinguish retrieval failure from tool execution failure without parsing English messages.

**Make optional quote checks available for the reviewer example.** A lightweight post-run checker can verify exact or normalised quoted spans against returned evidence and flag ambiguous matches. Start with an example or host-side audit, not a mandatory scientific-validation subsystem in the general runner. If users need a hard quote guarantee later, define an explicit structured evidence output contract and validation policy. A literal match alone still cannot certify that a claim is supported.

**Improve evidence efficiency only where needed.** The first search round was sensible, but the run consumed 20 of 24 permitted tool calls. Some returned excerpts overlapped, particularly Wendorff 2019. Total evidence returned was about 51k characters; the request JSON grew from 3.5k bytes at t1 to 62.4k bytes at t4. This is not a demonstrated scalability defect and the task completed comfortably, but it suggests testing longer corpora and less capable hosts before increasing default limits. Prefer measured improvements to retrieval relevance and context handling rather than adding embeddings or a complex memory system by default.

### P3 — Qualification work, not feature expansion

Perform a paired run with the same agent, skill, documents, granted capability and comparable limits through an actual configured modelSpell API route. Compare result status, accepted model actions, tool execution, output and traces; model prose need not be identical. Then compare against ordinary host-only research on the same corpus to measure whether AgentSpell adds useful reliability, auditability or portability beyond what the host already does. Include operator effort and elapsed time, not just final answer quality.

Exercise failure and recovery boundaries separately: malformed or stale reply, forbidden tool or out-of-scope source, exhausted turn/tool limit, interrupted job, Stop/cancellation and safe local-only refusal for an unapproved host. These are proposed qualification checks, not failures observed during this run. For local-only, verify the actual host trust boundary rather than equating a cloud sandbox with the user's local device.

### Changes not justified by this run

- Adding a CEO, team manager, planner hierarchy or mandatory fixed workflow.
- Adding a built-in PDF parser, vector database, web research engine or domain-specific medical evidence subsystem to the core package.
- Making a second inference provider or model key compulsory for self.
- Redesigning the turn protocol merely because the host needed four turns.
- Treating prompt compliance or an accepted final text as a security or factual guarantee.

## 8. Release decision and limitations

| Acceptance dimension | Verdict |
|---|---|
| Supplied ZIP installation | 🟩 Pass on the demonstrated Linux sandbox |
| Public reviewer via self | 🟩 Pass |
| Worker skill participation | 🟩 Pass (included in request and followed in output) |
| Multi-turn tool execution | 🟩 Pass on normal path |
| Result and trace persistence | 🟩 Pass; internal consistency independently checked |
| Scientific report usefulness | 🟩 Good for a targeted synthesis, subject to evidence limitations |
| Literal quotation fidelity | 🟨 11 direct matches, 2 layout-dependent matches |
| Setup friction | 🟨 Two failed starts; both resolved without owner |
| API/self parity | ⬜ Not tested |
| Local-only, security, recovery and cross-host compatibility | ⬜ Not tested |
| Superiority over direct ChatGPT | ⬜ Not tested |

**Final recommendation:** proceed with the current architectural approach and accept the self reviewer as a successful functional demonstration. Fix the filename/input handling friction and resolve the small documentation inconsistency. Other improvements should remain modest and evidence-led. This single successful job is insufficient to approve a general release, to establish all supported host claims, or to guarantee that lower-capability models can drive the same protocol effectively.

No source code, release archive, original scientific report or GitHub repository was changed as part of this assessment. The original run was not repeated. The assessment does not independently authenticate the host's model identity or verify its claimed locality, does not establish cost savings, and cannot exclude unrecorded activity outside the AgentSpell runtime. The self operator is a cooperative host with broader tool access; the runtime trace records what was submitted through AgentSpell, not every possible action by that host.

## 9. Evidence record

Primary materials used (all from the supplied trial artifacts):

- Development ZIP `agentspell-0.1.0-393f82a(3).zip`: `SKILL.md`, packaged reviewer and quote-evidence definitions, manifest and checksum list. Archive SHA-256 independently calculated: `125ba5661d214cbb6844fc9b5af842c8a34d89136406b0db44fd65386bf2ad2f`.
- `agentspell_self_review_bundle.zip`: `job/job.json`, `job/result.json`, `job/events.jsonl`, `job/requests/t1.json` through `t4.json`, `job/replies/`, `job/dispatch/`, `job/snapshot/`, `job/answer-t4.md`, and `operator/` installation, startup, advance, source-map and quote-check records.
- `PHF6_agentspell_report.md.txt`, `agentspell_result.json`, `agentspell_trace.jsonl`, `agentspell_errors.md.txt`: separately supplied copies of the trial outputs.

Colour key: 🟩 demonstrated positive result · 🟨 limitation or partial evidence · 🟧 issue · 🟦 recommendation · ⬜ untested.
