---
name: agentspell
description: Install agentSpell from this release and run an agent on an assignment using self (you answer every turn) or a model API. Use when asked to install agentSpell or run an agentSpell agent, reviewer or worker skill.
---
# agentSpell operator skill

agentSpell runs one agent on one assignment. With the **self** route, *you* are the model: agentSpell gives you one request per turn, you reply with a tool call or a final answer, and agentSpell's Python runner checks the reply, executes admitted tools, enforces limits and decides what happens next. No API key is needed.

Installing agentSpell activates no worker skills. Worker skills are job inputs you pass with `--skill`.

Drive the whole job yourself. Do not stop to ask the owner between turns. Stop only when the job ends, or when an error below tells you to ask.

## 1. Install

1. Find the release ZIP: an attachment (often under `/mnt/user-data/uploads/`) or a download. If it is a GitHub Actions artifact, it may be an outer archive that contains `agentspell-<version>-<sha>.zip`: extract the outer one and use the inner ZIP.
2. If the owner gave a SHA-256, check it first: `sha256sum <zip>` (or `python -c "import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" <zip>`). Stop and report a mismatch.
3. Extract into your workspace and install:
   ```bash
   mkdir -p ~/agentspell-release && cd ~/agentspell-release
   python3 -m zipfile -e /path/to/agentspell-*.zip .
   python3 agentspell/install.py
   ```
   `install.py` verifies every file against `SHA256SUMS`, creates `agentspell/.venv`, installs both bundled wheels with no network, and prints the interpreter and the `agentspell` command. Use that exact command path below (written `agentspell`).
   If venv creation fails, rerun with `--into-current` (add `--break-system-packages` only if pip refuses an externally managed interpreter).
4. Record `agentspell --version` and the `MANIFEST.json` source commit for your report.

The installation lives in the extracted directory (default `agentspell/.venv`). Whether it survives a fresh workspace depends on your host; if `agentspell` is missing in a new session, install again.

## 2. Prepare the inputs

- **Agent**: an attached `AGENT.md`, or a packaged one. `agentspell examples` prints paths of the packaged `reviewer` agent, `quote-evidence` skill and example harness. `--agent generic` selects the bundled generic agent (no tools).
- **Worker skills**: each attached worker `SKILL.md` is passed with its own `--skill PATH`, in the order the owner gave. A file named exactly `SKILL.md` must sit in a directory with the skill's `name`; if it does not (for example an upload directory), copy it to `inputs/<name>/SKILL.md` first. Keep same-named files distinct (separate directories).
- **Evidence**: agentSpell reads UTF-8 text only. Convert PDFs with your own tools first, in reading order and keeping page breaks: `pdftotext paper.pdf paper.txt` (do **not** use `-layout`: it puts two-column pages side by side and interleaves sentences, which breaks retrieval and exact quotes). `pdftotext` writes a form feed between pages; keep it, and `read_excerpt` then reports page numbers. Spot-check a two-column page for interleaving. Use `--document FILE` for long papers (listed by name; the agent reads passages through `read_excerpt`) and `--context FILE` for short material shown in full.
- **File names**: any ordinary filename works as a document label, including spaces and parentheses (for example `41375_2024_Article_2340(1).txt`). Put paths in double quotes and do not backslash-escape characters inside the quotes. The label is the file name; give same-named files distinct names before staging.
- **Eligibility**: only stage material that is public or already approved for this host. If the owner marked anything device-only, do not upload it here; say so.

## 3. Start the job

```bash
mkdir -p ~/agentspell-jobs && cd ~/agentspell-jobs
agentspell start \
  --agent "$(agentspell examples | python3 -c 'import json,sys;print(json.load(sys.stdin)["reviewer_agent"])')" \
  --task "Discuss the role of PHF6 in clonal haematopoiesis (CHIP)." \
  --document /path/paper1.txt --document /path/paper2.txt \
  --grant read_excerpt \
  --skill /path/quote-evidence/SKILL.md \
  --host "<your host name and version>" \
  --job-dir phf6-review
```

Add `--local-only` when the owner says to keep the job within this host. Omit `--skill` for a run without worker skills. `start` prints the first request as JSON.

## 4. Answer every turn

Read the request that `start`, `advance` or `show` **prints** (under `request`). It contains `run_id`, `turn_id`, `instructions` (who you are for this job; full view), `messages` (full view) or `new_messages` (compact view), `tools`, `output`, `remaining` and `reply` (the exact reply shapes for this turn). The files under `requests/` are agentSpell's internal record of the full logical request; they do not carry `reply` and you do not need to read them unless a message points to a `content_file`.

1. If a message has a `content_file` (or `text_file`) instead of inline content, read that file.
2. Act as the agent in `instructions`. Use only the evidence in the messages and results returned by agentSpell tools. Do not use your own search, browsing or file reading to gather evidence for the answer.
3. Write exactly one reply as a JSON file in the job directory, then submit it from there:
   ```bash
   cd ~/agentspell-jobs/phf6-review
   python3 - <<'EOF'
   import json
   json.dump({"run_id": "<run_id>", "turn_id": "<turn_id>", "type": "tool_calls",
              "calls": [{"name": "read_excerpt", "arguments": {"source": "paper1.txt", "query": "PHF6"}}]},
             open("reply.json", "w"))
   EOF
   agentspell advance --reply reply.json
   ```
   For a long final answer, write it to `answer-<turn_id>.md` in the job directory and reply `{"run_id": ..., "turn_id": ..., "type": "final", "text_file": "answer-<turn_id>.md"}`.
4. `advance` prints the next request (compact view: only new messages) or the terminal result. Repeat immediately until `status` is no longer `"pending"`.

Rules: copy `run_id` and `turn_id` from the current request; never invent call IDs (agentSpell assigns them); one reply per turn; never edit files under `snapshot/`, `requests/`, `replies/` or `dispatch/`.

## 5. Recovery

- **Lost context, new session or unsure what is pending**: `cd` to the job directory and run `agentspell show`. It prints the full outstanding request; answer that.
- **Exit code 3 (reply refused)**: nothing was consumed or executed. Run `agentspell show` and answer the turn it shows.
- **Duplicate notice**: your reply for that turn was already accepted; continue from the request printed with the notice.
- **Stop**: `agentspell stop` in the job directory ends the job; no further tools run.
- **Exit code 2 (preflight or input error)**: fix the input the message names (for example convert a PDF, or move a `SKILL.md` into its named directory) and start again. If it needs an owner decision, ask.

## 6. Report

When the job ends, run `agentspell result --no-events` and, for a review that quotes evidence, `agentspell audit-quotes`, both from the job directory (or pass `--job <job-dir>`). The audit matches each quote in the answer against the excerpts and inline documents actually delivered: exact, normalised, dehyphenated or unmatched. Report:

- `status`, the final answer (`text`), and any `error`;
- each tool call in `outputs` (name, arguments, status) and the excerpts delivered;
- agent ID and revision, active skills in order, and their SHA-256 digests;
- the quote audit counts and any unmatched or dehyphenated quotes (a match shows the words were delivered, not that they support the finding);
- counters (turns, tool calls, repairs); installed `agentspell --version`, modelSpell version and `MANIFEST.json` source commit;
- your host and version, how many `agentspell` invocations you made, and how many times the owner had to intervene (target: zero).

## API route (optional)

`agentspell run` runs the same job through modelSpell instead of you, for example on OpenRouter:

```bash
OPENROUTER_API_KEY=... agentspell run --agent <AGENT.md> --task "..." --document paper1.txt \
  --grant read_excerpt --endpoint openrouter --model <author/slug> --provider <provider-slug> --max-tokens 4000
```

Tool turns on OpenRouter need `--provider` (one pinned provider). Never print, log or save the key.
