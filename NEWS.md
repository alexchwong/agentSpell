# NEWS

## 0.1.0

- First release: run one agent on one assignment through modelSpell or `self`, the active coding assistant.
- `AGENT.md` definitions: Markdown instructions plus a versioned JSON metadata block with requested capabilities and output contract.
- Worker `SKILL.md` files add ordered procedures per run; they cannot grant tools or execute anything.
- Python API: `run()` for modelSpell bindings; `start_self()`, `advance_self()`, `show_self()`, `stop_self()` for self jobs.
- Host capabilities are Python callables with a JSON Schema subset; only agent-requested, host-granted tools are offered.
- Built-in read-only `read_excerpt` returns exact passages with source, character offsets, page numbers and match counts.
- Bounded runs: turn, tool-call, repair and time limits; Stop; partial text on exhaustion; no wrap-up model call.
- Uncertain tool outcomes are recorded and never replayed; self replies are claimed atomically and duplicates execute nothing.
- `local_only` withholds external or unknown-destination tools and refuses non-local API bindings before sending.
- CLI: `start`, `advance`, `show`, `stop`, `result`, `run`, `audit-quotes`, `ui`, `examples`.
- CLI `result` reports unfinished self-job progress; `stop` exits successfully when Stop is recorded.
- Tool calls default to 20 per model turn, not 24 per run; the 12-turn default is unchanged.
- `agentspell audit-quotes` classifies quoted passages as exact, normalised, dehyphenated or unmatched against delivered evidence.
- Browser workbench on 127.0.0.1 for selecting agents, skills, evidence and models, running, stopping and reporting.
- Offline release ZIP with operator `SKILL.md`, standard-library installer, bundled modelSpell 0.4.1 wheel and checksums.
