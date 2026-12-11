# agentSpell

Run one agent on one assignment. A harness imports agentSpell, supplies a task, evidence and a few Python callables, and receives a result. Each model turn is answered either through [modelSpell](https://github.com/alexchwong/modelSpell) (an API route) or by the coding assistant already running the job (`self`, no model API key).

The distribution is named `agentSpell`; the import name is `agentspell`. Python ≥ 3.10 on Linux, macOS, or Windows through WSL2. The only runtime dependency is modelSpell 0.4.1. Licensed under MIT (`LICENSE`). Development and release procedures are in [`DEVEL.md`](DEVEL.md); changes are in [`NEWS.md`](NEWS.md).

## Install

**Release ZIP (offline).** Download the ZIP from a [GitHub release](https://github.com/alexchwong/agentSpell/releases), extract it and run:

```bash
python3 agentspell/install.py          # verifies SHA256SUMS, creates agentspell/.venv, installs offline
```

It prints the interpreter and the `agentspell` command. Options: `--venv DIR`, `--into-current`, `--check-only`. No compiler, network lookup or API key is needed.

**Wheel.** Copy the URL-and-SHA-256-pinned requirements from the release's install notes, for example:

```bash
pip install "modelSpell @ https://github.com/alexchwong/modelSpell/releases/download/v0.4.1/modelspell-0.4.1-py3-none-any.whl#sha256=53c6ae74d758c0ae25fa52ace5c334424a6e52a85725f0f85bb7b4c4f4bec68c" \
            "agentSpell @ <release wheel URL>#sha256=<digest>"
```

## Use it from Python (modelSpell route)

```python
from agentspell import Agent, Document, excerpt_reader, model, run
from agentspell.paths import example_path
from modelspell import Endpoint

paper = Document.from_path("paper.txt", inline=False)          # listed by name; read through the tool
binding = model(Endpoint("openrouter"), "<author/slug>", max_tokens=4000,
                provider={"order": ["<provider-slug>"], "allow_fallbacks": False})
reviewer = Agent.load(example_path("reviewer/AGENT.md"))

first = run(reviewer, "Review the evidence", context=[paper], model=binding,
            capabilities=[excerpt_reader([paper])],
            skills=[example_path("skills/quote-evidence/SKILL.md")])
if first.ok:
    critique = run(reviewer, "Critique the first review", context=[paper, first], model=binding,
                   capabilities=[excerpt_reader([paper])])
```

Independent review and informed critique differ by one caller decision: whether the first result is passed as context. `examples/harness.py` is a runnable version.

`run()` blocks and returns a `RunResult`. Invalid definitions, selections, capabilities, locality or model settings raise `DefinitionError` or `PreflightError` before any model turn; every other outcome is reported in the result.

## Use it with `self` (a coding assistant answers)

Give an assistant that can run Python the release ZIP and say, for example: *"Install agentSpell from this release ZIP and run the reviewer on these papers using self."* The release-root `SKILL.md` teaches it to install, start the job and answer every turn through the CLI:

```bash
agentspell start --agent <AGENT.md|generic> --task "..." --document paper.txt --grant read_excerpt \
                 --skill <SKILL.md> --host "<host name>" --job-dir job
cd job && agentspell advance --reply reply.json     # repeat until the status is no longer "pending"
agentspell show            # full outstanding request after a lost context
agentspell stop            # no further dispatch or turns
agentspell result --no-events && agentspell audit-quotes
```

While a self job is unfinished, `result` exits 0 and prints a progress snapshot with `status`,
`pending_turn`, counters and tool outputs so far. It does not redeliver the request or resume work;
use `show` for that. A successful `stop` command exits 0 even though the job is `cancelled` (or
finishing an in-flight call). A terminal `result` still exits 1 for cancellation or failure.
Check `status` before auditing a result: an unfinished snapshot is not a final answer.

Each printed request carries `run_id`, `turn_id`, instructions, messages, tools, limits and the exact `reply` shapes. A reply is either a final answer (`text`, `text_file` or, for a JSON contract, `value`) or an ordered list of tool calls. agentSpell assigns call IDs, claims each reply atomically, and refuses stale, wrong-run, duplicate and post-Stop replies without executing anything. The same operations are available in Python as `start_self`, `advance_self`, `show_self`, `stop_self` and `result_self`.

## Workbench

`agentspell ui --open` (or `python ui.py --open` in an extracted release) starts a browser workbench on 127.0.0.1: select, upload or edit an agent; order worker skills; upload text evidence; grant tools; choose a model or `self`; Check, Run, Stop and rerun; read the answer, tool calls, events and run details; download a credential-free report. API keys come from `OPENROUTER_API_KEY` or a session field held in memory only.

## Definitions

**`AGENT.md`**: Markdown instructions plus the first fenced ` ```json ` block as metadata:

```json
{"format": "agentspell.agent/1", "id": "reviewer", "revision": "1",
 "description": "Reviews supplied evidence.",
 "capabilities": {"requested": ["read_excerpt"], "required": []},
 "output": {"type": "text"}}
```

`output` may instead be `{"type": "json", "schema": {...}}`. `Agent.generic()` (CLI `--agent generic`) is a bundled agent that requests no tools.

**Worker `SKILL.md`**: a procedure the caller selects for one run, in order. Supported frontmatter is a declarative subset of Agent Skills: single-line `name` (1–64 lowercase letters, digits, single hyphens) and `description`, optional `license`, `compatibility`, `allowed-tools` (recorded; grants nothing) and one indented `metadata` map of strings. A skill that needs a tool declares `agentspell.required_capabilities: '["read_excerpt"]'` under `metadata`. Block scalars, flow collections, nested maps, unknown keys and duplicate keys are refused with the file and field. A file named `SKILL.md` must sit in a directory with its `name`. Skills are read as text: nothing in them is fetched, installed or executed.

## Capabilities

A host registers `Capability(name, description, parameters, func, scope)`. `parameters` uses a JSON Schema subset (types, properties, required, additionalProperties, items, enum, const, numeric and length bounds, pattern; annotations `title`, `description`, `examples`, `default`). Only capabilities the agent requests and the host grants are offered. Arguments are validated before the callable runs.

- Return a `str`, any JSON value, or `ToolResult(content, meta)` to record machine-readable metadata with the call.
- Raise `CapabilityError` only when the failure had no external effect; the model gets an error result and may correct itself.
- Any other exception after invocation is an uncertain outcome: the batch stops and the call is never replayed.
- `scope` is `"within"` the approved boundary, `"external"` or `"unknown"` (default). Agent and skill files cannot set it.

`excerpt_reader(documents)` is the built-in read-only reader (`read_excerpt`): search by query or read by offset. Results give source, character range, page numbers when the text has form feeds, and `meta.matches`.

## Results, limits and locality

`RunResult` has `run_id`, `status` (`succeeded`, `failed`, `cancelled`, `timed_out`, `limit_exhausted`, `interrupted`, or `waiting` for self), `text` or `value`, `partial`, `error`, every tool call in `outputs`, `usage` and `cost` (`None` unless every turn reported them), counters, the agent and skill identities with SHA-256 digests, and events.

`Limits(max_turns=12, max_tool_calls_per_turn=20, max_repairs=2, max_seconds=1800, max_tool_result_chars=8000)` bounds a run; self jobs default to 7200 seconds. Each model reply has a fresh tool-call allowance. An oversized batch dispatches nothing. Exhaustion returns completed outputs and any unfinished text as partial, without a wrap-up call.

Migration from earlier 0.1.0 candidates: use `--max-tool-calls-per-turn` instead of `--max-tool-calls` for new CLI jobs. Self request consumers should read `remaining.tool_calls_per_turn` for the batch cap; `remaining.tool_calls` is only present for jobs with a cumulative budget. Existing saved self jobs preserve their original cumulative budget. Python callers can still explicitly opt into one with `Limits(max_tool_calls=...)`.

`local_only=True` withholds external and unknown-destination tools. On the API route it refuses any binding not declared `local=True` (OpenRouter never qualifies) before sending. On `self` it means *keep within this host*: choosing the host approves it for the run. agentSpell relies on caller declarations: it cannot inspect a host's inference routing or certify data residency.

## Current limitations

- Evidence is UTF-8 text. Convert PDFs first, in reading order with page breaks (`pdftotext paper.pdf paper.txt`, not `-layout`).
- No context-window preflight; provider errors are returned verbatim (sanitised).
- `audit-quotes` shows that quoted words were delivered, not that they support a finding.
- Self-route quality depends on the host model; the runner records only actions mediated by agentSpell.
- No cross-job memory, team scheduling or generated-script execution.
