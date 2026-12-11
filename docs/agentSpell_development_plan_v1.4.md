# agentSpell development plan

**Version 1.4 · 1 December 2026 · Proposed release 0.1.0 · Supersedes v1.3**

Build agentSpell as a standalone Python library that runs one agent on one assignment. A homemade harness should be able to import it, supply a task and a few Python callables, and receive a result. AgentWiz can use that same interface. The first release must work from a phone through a compatible coding-assistant host and from an ordinary Python installation. Development must follow the owner's established GitHub flow: initialise `main`, create `devel` from it, develop and test on `devel`, qualify a PR into `main`, then generate the final ZIP automatically on merge. Any authorised coding assistant can carry out a milestone from the same Git repository instructions.

**`self` for coding-assistant applications.** Use the assistant already active in any application that can run the installed Python CLI, read a pending request, submit its reply through the CLI and advance the job through completion. Local, remote, desktop and phone-accessible hosts can implement this contract. No vendor SDK, native skill registry or agentSpell provider API key is required for `self`. Publish the host capabilities and a dated list of environments actually tested.

## 🟦 Foundation · Three principles

**1. Define the worker once.** A versioned AGENT.md describes the agent’s mission, instructions, requested capabilities and expected output. The caller owns the assignment, evidence, route and limits and may select procedural skills for that run. A reviewer can serve a person, supervisor or debate harness without changing its definition.

**2. Supply context deliberately.** Each run starts with the evidence the caller assigns. Independent review and informed critique should differ by one caller decision: whether to include the first reviewer’s report. The runtime supplies its own turn history within that job. Cross-job memory is a future harness choice.

**3. Give Python control of the run.** The model can answer or request an action. One runner checks the request, executes an admitted capability and decides whether the job continues. The UI, command line and importing application share this behaviour.

## 🟩 Delivery · One dependency, two routes

modelSpell is the sole third-party runtime dependency, including for the UI and installer. Install its pinned release wheel alongside agentSpell. The modelSpell route calls the selected API. The self route uses the active assistant for every model turn and requires no model API key. Both routes are first-release requirements.

Design the public interface de novo. Borrow small, independently useful checks and regression cases from AgentWiz. Borrow NEL’s bounded handoff pattern. Keep other Spells and agent SDKs optional behind caller-supplied capabilities. A research harness can register web search while an offline reviewer can operate entirely on supplied documents.

<!-- next -->
## 🟦 Architecture · One job, two ways to answer

The runtime prepares each turn from the pinned agent and ordered worker skills, the assigned context, permitted actions and expected reply. Route selection happens once at run start. A repair or follow-up uses the same route. The diagram shows one turn and the decision that follows it.

```mermaid
flowchart TD
    A["Prepare turn"] --> B["modelSpell API"]
    A --> C["self via active host"]
    B --> D["Validate reply"]
    C --> D
    D --> E["Return result"]
    D --> F["Dispatch allowed action"]
    F --> A
```

**API route.** Use modelSpell’s public discovery, completion, tool-turn and cancellation functions. Keep its native replay data in the API adapter and preserve tool call IDs. A truncated or unclean turn cannot dispatch a tool. Refuse unsupported route settings visibly. Return token use and cost when reported. Test text and tool turns separately on the endpoint and model claimed to work.

**Self route.** Start in a job-specific directory. Each pending request carries a run ID, turn ID and reply contract. Submit a final answer or ordered tool calls with one invocation, `agentspell advance --reply -` for stdin or `agentspell advance --reply FILE` for a staged reply, from the job directory. The command returns the next pending request or terminal result directly. Include small new tool results and repair feedback inline, with scoped paths for large inputs. Persist the full logical request and record which view the host received. A continuing session may use the compact view. On resume or loss of conversation context, load the full pinned request before answering. The host supplies the run and turn IDs. Python assigns self call IDs deterministically from the accepted turn ID and call position, then persists them with the atomic reply claim. API calls retain provider IDs. The host advances every intermediate turn without owner relay.

**Shared tool turn.** Validate the entire envelope and unique call IDs before dispatch. An unclean turn or malformed envelope executes zero calls. If the batch exceeds the remaining call allowance, end as limit-exhausted before the first call. Otherwise handle attempts sequentially in request order, charge each attempt including denials, and recheck Stop and deadline before each dispatch. Before any next model request, provide one nonempty result per call ID. A denied or unknown tool or bad arguments yields a concise, sanitised error result under that ID so the model can correct its request within the existing limits. If execution may have had an effect and its outcome is uncertain, record the affected ID, mark later calls undispatched and terminate without replay. Preserve completed calls on interruption. A capability author may raise `CapabilityError` only when failure is known to have had no external effect. Return a sanitised error under that call ID and continue within the original allowance. Treat any other exception after invocation as uncertain and stop the batch. An exception message alone cannot establish whether a callable acted.

**Recovery and Stop.** Persist pending self turns atomically. Reopening a run returns its outstanding request. A consumed, stale, wrong-run or late reply cannot execute another action. Stop prevents new dispatch and signals an active API call. A tool already in flight can have an uncertain outcome. Record that state and forbid automatic replay. An interrupted API run may end as interrupted where native replay state cannot be reconstructed safely. Persist dispatch intent before invoking a callable. Atomically claim pending replies across concurrent advances. An unresolved dispatch intent after restart is an uncertain outcome. Check the deadline between calls and before each new dispatch. A callable already running may continue after Stop or the deadline. Report that distinction in the result.

**Parity and host visibility.** Compare the logical instructions, permitted dispatcher actions, validation, limits and terminal status for equivalent replies. Record separately which excerpts Python returned, which actions it denied and whether the answer followed the procedure. A host can have other tools and conversation context. A runner trace covers only actions mediated by agentSpell. Report model quality and adherence for the specific host or model exercised.

**Prompt and context size.** Build each logical request in stable order: agent, ordered skills, assigned evidence, task, then turn history. Keep changing counters outside the stable prefix. Cap each tool result with a documented limit, mark truncation explicitly and record the original and delivered sizes. Check the full accumulated request before each turn when reliable context limits and counts are available. Report confirmed context exhaustion distinctly, preserve provider errors when the cause is unknown and retain the original evidence without automatic compaction.

<!-- next -->
## 🟦 Developer contract · A harness in a few lines

The following interface is a design target. Keep one convenient blocking API for normal calls and one resumable CLI for self. A harness should need neither a server nor a framework subclass.

```python
from agentspell import Agent, run
reviewer = Agent.load("reviewer/AGENT.md")
first = run(reviewer, "Review the evidence", context=[paper],
            model=model, capabilities=[read_excerpt],
            skills=["skills/quote-evidence/SKILL.md"])
second = run(reviewer, "Critique the first review",
             context=[paper, first.text], model=model)
```

Here the caller supplies paper, a modelSpell model binding and a registered read_excerpt capability. The example assumes a successful first run. Ship an executable example that checks its status before starting the critique. A Python caller can also start and advance a self job through the same public operations as the CLI.

**Agent file.** Keep Markdown instructions human-editable. Use a fenced JSON metadata block readable by Python’s standard library, with format version, stable ID, revision, description, requested capabilities and optional required capabilities. Default output is text. Support an explicit structured output contract when requested. Validate versions, duplicate IDs and missing required capabilities before spending a turn. Snapshot the resolved definition and its explicitly supplied instructions for each run.

### Worker skills in 0.1.0

A worker skill is a reusable procedure selected by the caller. For example, the same reviewer can produce an ordinary review or one that quotes the evidence for every finding. Both use the same model binding, reviewer and runner.

| File | Who reads it | Effect |
|---|---|---|
| Release-root `SKILL.md` | Coding-assistant host | Install the verified package and advance the CLI. Installing the package activates zero worker skills. |
| Selected `AGENT.md` | The runner | Define the worker’s mission, standing instructions, capability requests and default output contract. |
| Selected worker `SKILL.md` | The runner | Add a procedure to this assignment, in caller-specified order. |

**Worker file format.** Read UTF-8 Markdown with `---` frontmatter and a nonempty procedure. Require single-line `name` and `description`. Accept optional `license`, `compatibility`, experimental `allowed-tools` and a `metadata` mapping of string keys to string values. Preserve these fields in the scoped snapshot. A skill’s `allowed-tools` field grants zero permissions. For an agentSpell-specific prerequisite, use the namespaced metadata key shown below. Its string value contains a JSON array of distinct capability names. Omission means zero prerequisites. Support plain and quoted single-line strings and one indented metadata map using the standard library. Document this declarative YAML subset and give the filename and field for unsupported forms, unknown top-level keys, duplicate keys or invalid values. Keep fenced JSON for `AGENT.md`. Validate the name before constructing paths: 1–64 lowercase ASCII letters, digits or hyphens, with no leading, trailing or consecutive hyphens. Reject duplicate active names before staging can overwrite a file. Stage loose attachments as `<validated-name>/SKILL.md` and check directory-name agreement for packaged skills. Publish and enforce a loader byte limit before decoding. Include examples of unsupported vendor frontmatter in the guide.

```markdown
---
name: quote-evidence
description: Tie each review finding to its source.
---
For each finding, quote a short supporting passage and identify its source.
If the supplied evidence is insufficient, say which finding lacks support.
```

A skill that specifically requires excerpt retrieval can add the following inside its frontmatter:

```yaml
metadata:
  agentspell.required_capabilities: '["read_excerpt"]'
```

**Selection.** Python accepts an optional ordered `skills` argument, defaulting to empty. The run-start CLI accepts repeatable `--skill PATH` in command order. The workbench displays the same ordered selection before Run. Every entry point calls the same loader. For a skill-only assignment select the bundled generic agent explicitly, exposed in Python as `Agent.generic()`, in the CLI as `--agent generic`, and in the workbench as “Generic”. It is an ordinary packaged agent definition that works on supplied text and context and requests zero tools. A procedure requiring tools needs an eligible agent.

**Authority and conflicts.** The eligible capability set is the intersection of agent requests and host grants. A skill’s requirements are prerequisites. Every required name must already be eligible. Omitting requirements leaves the eligible set intact. Reject duplicate active skill IDs and missing requirements before the first model turn. A caller-specified output contract takes precedence over the agent default. Worker skills can guide the content within that contract. The runner enforces the contract and bounds. If two prose instructions cannot both be followed, direct the worker to identify the conflicting instructions in its response using the established result or error path. Skill order determines presentation and confers no authority to override constraints.

**Run snapshot.** At start, resolve the explicitly selected files within the declared input roots, validate them and retain their exact contents in the job’s scoped state. Record agent ID and revision, skill IDs in order, source labels and SHA-256 digests. Use the saved contents for every model turn, repair and resumed self exchange. A fresh run reads the files again. Apply the run locality rule before staging instruction files and retain their snapshots under the same caller-controlled job policy as evidence. Keep the contents out of routine diagnostic exports.

**Run locality.** `local_only=True` applies to the entire assignment, including definitions, evidence, history and tool results. The caller decides whether the data may enter the selected environment before staging or uploading it. Device-only material requires a device-approved environment. Selecting a cloud host cannot override an upstream device-only restriction.

| Selected route | Meaning of `local_only=True` | Runner action |
|---|---|---|
| `self` | **Keep within this host.** For material already authorised in the selected host, explicit selection of `self` approves that host for the run. A host can be on-device or cloud-based. | Pin all model turns, repairs and resumes to that host. Withhold external and unknown-destination capabilities. Fail preflight if a required capability is withheld. No second upload or approval prompt is required. |
| modelSpell API | Use a caller-approved local model binding and locally scoped capabilities. | Reject remote or unknown bindings before sending inputs. Apply the same capability checks at dispatch. |

The approved host boundary is the service or tenant selected by the caller. Record the caller or harness declaration, approved host identity, route and dispatcher decisions. A shared cloud infrastructure provider alone does not establish a common boundary. agentSpell relies on the caller’s host and callable declarations. It cannot inspect the host’s internal inference routing, police the host’s independent actions or certify physical data residency.

**Resource scope.** A worker skill is self-contained. The caller can stage a rubric or reference as ordinary context. The loader treats embedded links, commands and script examples as text. Skill loading performs no discovery, reference traversal, remote fetching, package installation, execution or agent generation. This release targets the documented declarative subset of Agent Skills.

**Capabilities.** A host registers a name, description, argument contract and callable. Offer only capabilities both requested and granted for that run. Validate names and arguments before invoking any callable. Start with a documented subset of JSON Schema sufficient for the shipped example, and reject unsupported keywords at load time. Imported Markdown cannot grant permissions or execute scripts. A workflow, another Spell or a future agent can be exposed through the same interface. Accept descriptive schema annotations `title`, `description` and `examples`. Document supported validation keywords and schema dialects, and reject an unsupported `$schema` declaration before execution. For restricted runs the caller registers each callable’s destination scope as within the approved boundary, external or unknown (default). This declaration belongs to the caller, never to agent or skill files. A callable that accepts arbitrary destinations needs a caller-supplied wrapper restricting them to the approved boundary before it can be declared within scope.

**Return contract.** Supply run ID, status, final text or structured value, actual error, outputs and usage if known. A self run can also be waiting for a reply. Distinguish failure, cancellation and limit exhaustion. By default allow 12 model turns per run and 20 tool calls per turn, not a shared tool-call allowance across turns. Bound repair attempts and elapsed time separately. A caller can inspect events and request Stop. Never infer zero cost from missing telemetry. On `limit_exhausted`, return completed tool outputs and label any available unfinished assistant text as partial. Make zero extra model calls for wrap-up.

**Public surface.** Version the definition, self exchange and result formats. Document breaking changes. Ship a permissive licence, a minimal working example and a migration note whenever a public contract changes. Use private helpers freely behind those contracts.

<!-- next -->
## 🟩 Distribution · One release, three entry points

```mermaid
flowchart TD
    A["PR candidate / exact CI revision"] --> B["Unpublished candidate ZIP"]
    B --> C["self and API acceptance"]
    C --> D["Owner approves merge"]
    D --> E["main merge commit"]
    E --> F["Build and verify final ZIP plus wheel"]
    F --> G["GitHub Actions artifact"]
    G --> H["Owner approves versioned Release"]
```

**GitHub Release.** After approval, publish the already-verified main-commit ZIP, importable wheel and SHA-256 sums without silently rebuilding from a different revision. The PR ZIP is an unpublished candidate; the post-merge ZIP is the authoritative final build, and both must record the exact source revision. The ZIP contains a single agentspell directory with SKILL.md, a standard-library installer, the example reviewer, generic agent, example worker skill, the test UI launcher, both wheels, licences, and a manifest of pinned versions and hashes. Include the generic agent and example definitions as installed package resources so wheel users can run the same examples. Bundle the exact upstream modelSpell release wheel. Check its upstream digest before bundling. Keep the wheel’s dependency metadata compatible with offline installation from the bundled wheel directory.

**Using `self` in a compatible application.** The owner’s prompt should suffice: “Install agentSpell from this release ZIP and run the reviewer on these papers using self.” SKILL.md teaches the host to verify the package, install into a workspace environment, select self, and drive the CLI to completion. Support an attached ZIP when release downloads are unavailable. Document where the installation lives and what survives a fresh workspace. Treat native skill discovery, workspace installation and persistence as separate claims. Demonstrate each claimed host feature. The host may read the release-root operator instructions directly if native skill discovery is unavailable.

**Local install.** After extracting the ZIP, one documented Python command installs it without a compiler, network dependency lookup or API credentials. Proposed command from the extracted directory: `python install.py`. Print the interpreter and runnable command on success. For developers, publish an exact wheel install example that resolves the supported modelSpell wheel. Verify both paths in clean environments. Target Python 3.10+, Linux, macOS and Windows through WSL2.

**Phone attachment example.** “Install the attached release ZIP. Use the attached reviewer AGENT.md and quote-evidence SKILL.md to review these papers using self.” The release’s operator skill retains its name and description frontmatter. It instructs the host to stage the selected attachments in the job workspace, preserve distinct paths for same-named files and pass each selected worker skill to the CLI. Determine host and data eligibility before staging. Remote hosts receive only cloud-eligible material. The run report identifies the actual agent and active skills.

<!-- next -->
## 🟩 GitHub pipeline · Owner's established branch-and-release sequence

**Initialisation (one time).** Create `alexchwong/agentSpell` with `main` as the default branch; make the initial README commit on `main`. Create `devel` from that exact `main` commit. Thereafter, ordinary development takes place on `devel`, not `main`. The first `devel` bootstrap adds the versioned development plan under `docs/`, short shared `AGENTS.md` and `CLAUDE.md` instructions pointing to that plan, and a concise `docs/STATUS.md` milestone/verification ledger. These files let a new coding-assistant session continue from Git rather than relying on its predecessor's chat history.

**Automatic CI on every `devel` push.** A source commit automatically runs normal deterministic `pytest`, code/import/security smoke where implemented, and the supported Python/OS test matrix. The developer fixes red checks and commits again; the owner does not have to start the workflow manually. Building an unpublished convenience ZIP on every push is optional, not a release gate and not required for ordinary development.

**PR candidate and release checks.** The owner asks the assistant to open a pull request **from `devel` into `main`**. On PR open/update, GitHub Actions runs the normal tests plus release-level checks: pin and hash verification, wheel build, offline release ZIP assembly, clean install from that ZIP in isolation, third-party import, syntax/schema/runtime/Stop/security regressions, and checksums. Upload the exact candidate package and manifest as a **downloadable workflow artifact** (not a GitHub Release). The candidate artifact name identifies PR and checked revision. Capture the PR's actual tested ref and tested head SHA (GitHub PR checks may run on a synthetic test-merge ref). If `devel` or `main` changes, update/rerun required checks; stale results do not authorise merge. The candidate ZIP may be downloaded by an authenticated owner on iOS and attached to a fresh compatible host session, or consumed directly by an authorised cloud assistant that can retrieve the Actions artifact. Extract the actual installer ZIP if GitHub wraps it in its own artifact archive.

**Candidate live qualification.** Before merge, install the exact candidate ZIP in a fresh compatible host and complete the public tool-using `self` task from a phone without a provider API key or manual replies. Run the matching OpenRouter/modelSpell task with an authorised credential. The assistant drives both trials outside credential-free CI. Record the candidate SHA and digest, host and version if available, capabilities exercised, evidence, deviations and owner verdict in the PR/STATUS ledger. One qualifying phone-accessible host suffices for release. Additional hosts can run the same test independently.

**Automatic final ZIP on merge.** When the approved PR is merged, GitHub's `push` event on `main` automatically checks out its exact new `GITHUB_SHA`, reruns final source/installed-package verification, builds the release wheel and ZIP once, generates the per-file SHA-256 manifest, and uploads them as a named Actions artifact (for example, `agentSpell-main-<shortsha>`). Do not select a SHA by hand in normal operation and do not require a manual `workflow_dispatch` just to make the ZIP. Include full commit SHA, source tree/manifest digest, modelSpell version and wheel digest in build provenance. If post-merge verification fails, do **not** publish. A GitHub merge commit or squash commit can differ from the PR head, so the final artifact's checksum may differ from the candidate even when the tested files are logically equivalent; never claim binary identity without comparing bytes. Record and compare the tested merge-ref tree ID and final `main` tree ID alongside their commit IDs. Use tree, wheel, installer and manifest differences to decide which qualification to repeat. Commit provenance can legitimately change final package bytes.

**Versioned publication is a separate approval.** After final artifact validation and any self-host acceptance needed on the actual final package, the owner explicitly authorises `v0.1.0` publication. A protected tag/release job selects only the previously verified `main` SHA, uploads/promotes the **exact existing final artifacts and checksums** (no rebuild from a different source), then verifies the public downloads. A manually approved publish action is acceptable; it is **not** a manually initiated ZIP build. Avoid allowing a new `main` commit to alter what an older approval publishes. Publish only the approved version once; development continues on `devel`.

**Proposed workflow split.** `.github/workflows/ci.yml` handles `push: devel` and any necessary shared tests. `.github/workflows/pr-release-checks.yml` handles `pull_request: main` and builds the candidate artifact. `.github/workflows/main-package.yml` handles `push: main` and produces the final artifact after checks. An optional separately authorised publication workflow handles tagging and GitHub Release asset promotion. The workflow files must be in the repository; an authoring assistant cannot make these triggers exist through a prompt alone. Protect `main` with a required PR, required checks and disabled direct pushes when supported. If merge queue is enabled, add `merge_group` events for required checks. For security, untrusted PRs cannot receive release credentials; `main` publishing uses narrowly scoped permissions.

**Answer to the owner's ZIP question.** Normal path: no manual action and no commit selection. The workflow reads the event SHA. A manual rerun or an explicit-ref build may be exposed solely for recovery, archival rebuild or a deliberately approved hotfix, with ref validation and recorded provenance. An Actions artifact is temporary and may arrive in an outer GitHub ZIP; a public GitHub Release is durable and separate.

## 🟩 Development · Commit and deliver remotely

**Repository and authority.** Use `alexchwong/agentSpell`, with initial `main` then `devel` integration. The owner can direct an authorised coding assistant from a phone to implement, test and commit on `devel` on their behalf. Use scoped commits when GitHub permissions permit; if direct `devel` is restricted, push a task branch and integrate through a PR **into `devel`**, not `main`. Report actual commit link and CI outcome. The owner authorises the final `devel` → `main` PR, merge and version publication separately. Bootstrap requires a writable repository and permission to modify workflow files. Coding assistants must not race one another on the same branch; handoff uses committed `docs/STATUS.md` and the Git tree.

**Milestone 1 · Installable skeleton.** Establish package, licence, devel CI, PR candidate and main packaging workflows, developer guide and pinned dependency. Build the wheel and offline ZIP early. Acceptance: a clean environment installs from the ZIP and a separate Python project imports the installed package.

**Milestone 2 · Callable agent.** Implement the shared definition loader, explicit skill selection, generic agent, preflight, instruction snapshots, caller-owned context, host capabilities, bounded loop, cancellation and result records. Wire the modelSpell adapter. Acceptance: an installed reviewer retrieves a supplied excerpt, returns a result and can be called twice by the example harness. As soon as one admitted callable works, run the early self trial below before further workbench or API polish.

**Milestone 3 · Early self feasibility and recovery.** Start with a development ZIP in a fresh phone-accessible host. From one owner prompt, install, stage a public document and the selected definitions, read an excerpt through the runner, advance every turn and return a report. Repeat with interruption, resume and duplicate submission. Verify one dispatch per accepted call and no automatic replay of uncertain actions. Finish the durable exchange and bounded repair before polishing the UI. If routine owner relay persists after fixing recoverable integration issues, record the blocker and seek an explicit owner decision on deferral before describing an API-only build as the release. Repeat live acceptance on the actual PR candidate. Count CLI invocations, observed host actions and intermediate owner interventions. Publish the measured counts for the tested host. Acceptance requires zero intermediate owner interventions.

**Milestone 4 · Browser workbench.** Ship a standard-library localhost UI accessible via one launcher, proposed as `agentspell ui`. Select, upload or edit an agent, select or upload worker skills, inspect their order and preflight errors, choose a model, supply evidence, toggle granted tools, Run, Stop and rerun fresh. Show the answer first, expandable events, actual errors and a credential-free downloadable report. Self mode displays the pending turn and can accept a reply for inspection. Show the pinned agent revision and ordered skill identities and digests in run details. The operator skill drives the shared runner through the CLI when the browser UI is unavailable. For self runs display “Keep within this host” in the locality control and report, alongside the selected host.

**Milestone 5 · PR candidate to release.** Open `devel` → `main` PR, let PR CI build/check the candidate artifact, and complete the paired skill qualification below on both routes before owner merge approval. Merge triggers a new verified `main`-SHA ZIP/wheel build and upload automatically; use that exact verified artifact for subsequent publication approval. If final artifact differs from the PR candidate, record the differences and rerun any affected qualification, including the self route when warranted. Then publish the verified build without a different-source rebuild, verify downloaded hashes and issue a changelog, install instructions and tested-model record. Remote handover includes PR, tested candidate SHA/hash, merge SHA, Actions artifact links, qualification links, release URL and any unverified platform or endpoint.

<!-- next -->
## 🟧 Acceptance · What the first release must prove

**Real task.** Use the same public papers and reviewed agent to discuss PHF6 in CHIP. Give it a read-only excerpt tool so it can choose evidence. Keep agent revision, supplied evidence, allowed tool and bounds fixed across routes. Inspect the excerpt returned by the dispatcher and source attribution. Assess scientific usefulness separately from execution parity.

**Paired skill qualification.** On the same candidate, run the public reviewer task twice per route, once without skills and once with the shipped quote-evidence skill. Keep the task, evidence, agent, model selection within each route, capability grants and limits fixed. Confirm the recorded procedure is present only when selected and the eligible tools and output contract match. Inspect whether the skill-enabled review pairs each supported finding with an accurate quote and source and identifies gaps. The baseline may independently quote evidence. Record actual adherence separately from instruction delivery in the existing JSON report. Match each quote against the exact excerpt delivered. Record exact and Unicode- or whitespace-normalised matches separately, retain both original strings in the scoped qualification evidence and flag dehyphenated candidates for inspection. Assess whether it supports the finding separately.

**Deterministic checks.** Swap agents and inspect their distinct mission instructions. Exercise zero, one and two ordered skills and a generic-agent text job. Verify duplicate IDs, invalid metadata and unmet prerequisites fail before either adapter is called. Confirm an undeclared or denied tool remains unavailable even if a skill requests it in prose. Edit an input file after starting a job and force a repair or resume. The active run must use the saved bytes and digest, and a fresh run must see the edit. Exercise Python, CLI and workbench selection through the shared loader. Include these checks in the existing verification command. Drive the shared loop with scripted replies in CI: two call IDs in one turn, a recoverable error and correction, oversized batch with zero dispatch, and interruption after dispatch intent. Check exactly one output per ID on continuation, Stop between calls, truncation markers and the local-only refusal. Live host and API evidence qualify actual model behaviour. Exercise stdin and file submissions, stable self IDs on duplicate submission, full-request resume, `CapabilityError` versus an unexpected exception and partial results on exhaustion. Test restricted self runs with an already-approved cloud host and an in-boundary excerpt reader. Verify zero dispatch to external or unknown tools and preflight failure for a required withheld tool. Test API rejection of nonlocal bindings and pre-upload refusal by the example harness for device-only data.

**Remote owner experience.** Download the unpublished PR candidate ZIP from GitHub Actions on iPhone (unpack its outer artifact archive if needed); attach the inner installer ZIP to a compatible coding-assistant host and ask it to install and run it. Verify that the tool turn, final report and actual installed versions are visible. The assistant completes all intermediate exchanges. Test a fresh workspace separately before promising reuse across sessions.

**Developer experience.** Run the published example from a clean project with the release wheels. First run two reviews with separately supplied context. Then pass the first report into a critique. Confirm the intended inputs from the run records. AgentWiz, webSpell and scriptSpell are absent throughout.

**Control checks.** On both routes exercise a denied tool, bad arguments, malformed final output, a turn limit and Stop. For self also interrupt between request and reply, submit twice, and submit after Stop. Record whether an owner action independently halted further dispatcher actions on the self route. An expired deadline proves timeout only. Keep credentials out of logs, manifests and artifacts. Use public or explicitly cloud-eligible inputs for remote hosts and APIs.

**Evidence and ownership.** DEVEL.md gives one-line verification commands with a model parameter where applicable. One script aggregates results into one JSON report, retaining actual error text with secrets removed. CI covers deterministic checks. Run the live API trial on OpenRouter with an authorised credential and the live self trial inside a compatible host. Record a local LM Studio or llama-server result when available. A pending local trial stays visible without making routine laptop work an owner requirement. Expose modelSpell’s opt-in rate-limit recovery within the run deadline. Report available token and cost figures. General retries, hard spend caps and nested budgets remain deferred. Log a transient provider failure and any fresh rerun as separate attempts, preserving the error and the verdict for each. A failed attempt supplies no passing evidence.

**Release boundary.** v0.1 ships when both model routes complete the installed task, a third-party caller uses the public API, the UI exercises the real runner, the PR qualifies, the approved merge triggers a verified final ZIP and the public release uploads that exact SHA-identified package. Keep team scheduling, persistent agent memory, arbitrary generated-script execution and AgentWiz migration for later independently justified work.

## 🟧 Minimal prompts and cross-assistant handoff

Use the same repository plan, developer entry instructions and `docs/STATUS.md` for every coding assistant. Commit `docs/agentSpell_development_plan_v1.4.md` early on `devel`. Git carries the handoff between sessions.

- Bootstrap: `Implement the attached plan's bootstrap: shared repo instructions, STATUS and CI on devel. Test and commit.`
- Build: `Implement plan Milestone N on devel. Test, update STATUS and commit.`
- Handoff: `Read the plan, AGENTS.md/CLAUDE.md and STATUS on devel. Continue the next unfinished milestone. Test and commit.`
- PR: `Open devel -> main PR. Let release checks build the candidate ZIP. Report artifact, SHA and failures; do not merge.`
- Compatible-host acceptance: `Install the attached candidate ZIP. Run the PHF6 reviewer using self with and without the quote-evidence worker skill. Drive every CLI turn and return both reports and traces.`
- Post-merge: `After the owner merges, verify the automatic main ZIP workflow, SHA-256 sums and recorded final commit. Do not publish.`
- Publication (separate approval): `Publish v0.1.0 from the verified main artifact and confirm its published hashes. Do not rebuild from another revision.`

## Design references

[NEL self runner](https://github.com/alexchwong/ngs_evidence_layer/blob/devel/workflows/proforma_v1/self.py) · [NEL host skill](https://github.com/alexchwong/ngs_evidence_layer/blob/devel/workflows/proforma_v1/SKILL.md) · [modelSpell public API](https://github.com/alexchwong/modelSpell/blob/devel/README.md) · [modelSpell release practice](https://github.com/alexchwong/modelSpell/blob/devel/DEVEL.md) · [Agent Skills specification](https://agentskills.io/specification) · [GitHub workflow triggers](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) · [GitHub workflow artifacts](https://docs.github.com/en/actions/tutorials/store-and-share-data)
