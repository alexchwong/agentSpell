# agentSpell release

Run one agent on one assignment, through modelSpell (an API) or `self` (the coding assistant already running the job).

## Install (Python 3.10+, Linux, macOS, Windows via WSL2)

```bash
python3 install.py
```

Verifies `SHA256SUMS`, creates `.venv` here, installs the bundled agentSpell and modelSpell wheels offline (no compiler, no network lookup, no API key) and prints the `agentspell` command. Options: `--venv DIR`, `--into-current`, `--check-only`.

## Contents

| Path | What |
|---|---|
| `SKILL.md` | Operator skill for coding-assistant hosts: install, then drive the `self` CLI to completion |
| `install.py` | Standard-library installer |
| `ui.py` | Launches the browser workbench (`python ui.py --open`) on 127.0.0.1 |
| `tools/qualify.py` | Owner qualification: paired API trial and one JSON report (run with `.venv/bin/python`) |
| `wheels/` | agentSpell wheel and the pinned modelSpell wheel |
| `examples/` | `reviewer/AGENT.md`, `skills/quote-evidence/SKILL.md`, `agents/generic/AGENT.md`, `harness.py` (also installed in the package; `agentspell examples` prints their paths) |
| `MANIFEST.json` | Versions, pins, source commit and tree, per-file SHA-256 |
| `LICENSE`, `licenses/` | MIT licences for agentSpell and modelSpell |

## Quick use

```bash
agentspell start --agent generic --task "Summarise this" --context notes.txt --job-dir job
# answer each printed request, then from the job directory:
agentspell advance --reply reply.json
```

Python:

```python
from agentspell import Agent, Document, excerpt_reader, model, run
from modelspell import Endpoint
paper = Document.from_path("paper.txt", inline=False)
binding = model(Endpoint("openrouter"), "<author/slug>", max_tokens=4000,
                provider={"order": ["<provider-slug>"], "allow_fallbacks": False})
result = run(Agent.load("reviewer/AGENT.md"), "Review the evidence", context=[paper],
             model=binding, capabilities=[excerpt_reader([paper])])
print(result.status, result.text)
```
