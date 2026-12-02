# Changelog

## 0.1.0 (unreleased)

First release. Public contracts introduced (all versioned):

- **Agent definition** `agentspell.agent/1`: Markdown instructions plus one fenced JSON metadata block (`format`, `id`, `revision`, `description`, `capabilities.requested/required`, `output`).
- **Worker skills**: a documented declarative subset of Agent Skills frontmatter (`name`, `description`, `license`, `compatibility`, `allowed-tools` (grants nothing), `metadata` with `agentspell.required_capabilities`).
- **Python API**: `Agent`, `Document`, `Capability`, `ToolResult`, `excerpt_reader`, `Limits`, `model`/`ModelBinding`, `run`, `StopHandle`, `RunResult`; self route `start_self`, `advance_self`, `show_self`, `stop_self`, `result_self`.
- **Self exchange** `agentspell.self.request/1` and reply envelopes (`final` with `text` / `text_file` / `value`; `tool_calls`), job directory format `agentspell.job/1`.
- **Result** `agentspell.result/1`; statuses `succeeded`, `failed`, `cancelled`, `timed_out`, `limit_exhausted`, `interrupted`, `waiting`.
- **CLI** `agentspell start | advance | show | stop | result | run | audit-quotes | ui | examples`.
- **Release ZIP** `agentspell.release/1` manifest; offline `install.py`; operator `SKILL.md`; workbench launcher `ui.py`.

Runtime dependency: modelSpell 0.4.1 (pinned wheel, SHA-256 checked).

Migration: none (first release).
