#!/usr/bin/env python3
"""Build docs/owner_release_guide.pdf (reportlab; dev tooling only, not shipped)."""
from __future__ import annotations

import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (CondPageBreak, KeepTogether, PageBreak, Paragraph, Preformatted, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
pdfmetrics.registerFont(TTFont("DV", FONT_DIR / "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DVB", FONT_DIR / "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("DVI", FONT_DIR / "DejaVuSans-Oblique.ttf"))
pdfmetrics.registerFont(TTFont("DVM", FONT_DIR / "DejaVuSansMono.ttf"))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DVB", italic="DVI", boldItalic="DVB")

INK = colors.HexColor("#1d1d1b")
MUTED = colors.HexColor("#5f5f5a")
ACCENT = colors.HexColor("#2d5fa8")
LINE = colors.HexColor("#d9d9d3")
SOFT = colors.HexColor("#f3f3ef")
GOOD = colors.HexColor("#e6f2ea")
TODO = colors.HexColor("#fff4e0")

ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Title"], fontName="DVB", fontSize=20, leading=25, textColor=INK,
                    alignment=TA_LEFT, spaceAfter=4)
SUB = ParagraphStyle("SUB", fontName="DV", fontSize=10.5, leading=14, textColor=MUTED, spaceAfter=10)
H2 = ParagraphStyle("H2", fontName="DVB", fontSize=14, leading=18, textColor=INK, spaceBefore=12, spaceAfter=6, keepWithNext=1)
H3 = ParagraphStyle("H3", fontName="DVB", fontSize=11.5, leading=15, textColor=ACCENT, spaceBefore=8, spaceAfter=3, keepWithNext=1)
BODY = ParagraphStyle("BODY", fontName="DV", fontSize=10.5, leading=14.5, textColor=INK, spaceAfter=5)
SMALL = ParagraphStyle("SMALL", parent=BODY, fontSize=9, leading=12, textColor=MUTED)
BUL = ParagraphStyle("BUL", parent=BODY, leftIndent=14, bulletIndent=4, spaceAfter=2)
CELL = ParagraphStyle("CELL", fontName="DV", fontSize=9, leading=12, textColor=INK)
CELLB = ParagraphStyle("CELLB", parent=CELL, fontName="DVB")
CODE = ParagraphStyle("CODE", fontName="DVM", fontSize=8.3, leading=11, textColor=INK, backColor=SOFT,
                      borderPadding=(5, 6, 5, 6), leftIndent=6, rightIndent=6, spaceBefore=3, spaceAfter=8)
NOTE = ParagraphStyle("NOTE", parent=BODY, backColor=TODO, borderPadding=(6, 7, 6, 7), leftIndent=7,
                      rightIndent=7, spaceBefore=4, spaceAfter=9)

story: list = []


def p(text, style=BODY):
    story.append(Paragraph(text, style))


def bullets(items, style=BUL):
    for t in items:
        story.append(Paragraph(t, style, bulletText="•"))


def steps(items):
    for i, t in enumerate(items, 1):
        story.append(Paragraph(t, BUL, bulletText=f"{i}."))


def code(text):
    story.append(Preformatted(text.strip("\n"), CODE))


def note(text):
    story.append(Paragraph(text, NOTE))


def table(rows, widths, header=True, shade=None):
    data = [[Paragraph(c, CELLB if (header and r == 0) else CELL) for c in row] for r, row in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
             ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), SOFT))
    for r, colr in (shade or {}).items():
        style.append(("BACKGROUND", (0, r), (-1, r), colr))
    t.setStyle(TableStyle(style))
    story.append(KeepTogether([t]) if len(rows) <= 12 else t)
    story.append(Spacer(1, 6))


W = A4[0] - 36 * mm


# ------------------------------------------------------------------------------------------
p("agentSpell 0.1.0: owner guide to the remaining release tasks", H1)
p("Reissued 2 December 2026, after the G5 recovery and G8 download trials. Covers only what is left "
  "for <b>alexchwong/agentSpell</b> PR #1 (devel → main). Supersedes the first edition.", SUB)

p("What is left", H2)
p("All phone-host trials are done. What remains needs your laptop and your OpenRouter key (part A), "
  "then GitHub actions that only you can take (part B). The builder (Claude) records each result and "
  "verifies the final package.")
table([
    ["Step", "What", "Gate", "Where", "Time"],
    ["A1–A5", "Prepare the laptop: Python, poppler, candidate, papers, key with a spending cap", "", "Laptop", "20 min"],
    ["A6", "Choose a tool-capable model and one provider", "", "Laptop", "10 min"],
    ["A7", "Paired API trial: reviewer without and with quote-evidence", "G6", "Laptop", "10–20 min"],
    ["A8", "Developer example: two reviews, then a critique", "G7", "Laptop", "10–20 min"],
    ["A9", "Check the results and send them to the builder", "G9", "Laptop, chat", "10 min"],
    ["B1", "One-time GitHub settings: protect main, create the release environment", "", "github.com", "10 min"],
    ["B2", "Merge PR #1", "G10", "github.com", "5 min"],
    ["B3", "Builder verifies the final main artifact", "G11", "Chat", "5 min"],
    ["B4", "Approve publication of v0.1.0", "G12", "github.com", "5 min"],
], [16 * mm, 92 * mm, 14 * mm, 26 * mm, W - 148 * mm])

p("Where things stand", H2)
table([
    ["Gate", "Requirement", "State"],
    ["G1, G2", "CI green; candidate byte-reproducible on four OS/Python combinations and outside CI", "Done"],
    ["G3, G4", "Self paired trial (without/with skill); bare audit-quotes on a real host", "Done (af35414)"],
    ["G5", "Self recovery: lost context + show, duplicate reply, reply after Stop", "Done (1adc58f)"],
    ["G8", "Candidate downloaded from GitHub Actions and attached to a fresh host", "Done (1adc58f)"],
    ["G6", "Paired API trial on OpenRouter", "You: A7"],
    ["G7", "Developer example from a clean project", "You: A8"],
    ["G9", "Qualification report (self part already collected)", "You + builder: A9"],
    ["G10–G12", "Merge, final artifact check, publication", "You + builder: part B"],
], [20 * mm, 118 * mm, W - 138 * mm], shade={1: GOOD, 2: GOOD, 3: GOOD, 4: GOOD})
note("<b>Which candidate:</b> use the one in the newest “Current candidate” comment on PR #1. It must be "
     "built from this edition’s commit or later: earlier candidates lack the <font name='DVM'>qualify.py "
     "models</font>, <font name='DVM'>providers</font> and <font name='DVM'>check</font> commands used in part A. "
     "The package itself is unchanged from the builds you already qualified; the builder confirms that in "
     "each comment, so your earlier results carry over.")

p("Decision needed from you", H3)
p("The G5 trial showed two small CLI rough edges: <font name='DVM'>agentspell result</font> on an "
  "unfinished job exits 1 instead of reporting progress, and <font name='DVM'>agentspell stop</font> exits 1 "
  "even though the Stop worked. Fixing them now changes the qualified package and means repeating G3 and "
  "G5. The builder recommends <b>deferring both to 0.1.1</b>. Tell the builder your choice when you send "
  "the A9 results.")

# ------------------------------------------------------------------------------------------
story.append(CondPageBreak(120 * mm))
p("Part A. Laptop and OpenRouter (G6, G7, G9)", H2)
p("Work in a terminal on macOS or Linux. On Windows, use an Ubuntu terminal under WSL2; your Windows "
  "Downloads folder is <font name='DVM'>/mnt/c/Users/&lt;you&gt;/Downloads</font> there. Every command "
  "below is typed into the same terminal window, in order. Lines starting with "
  "<font name='DVM'>#</font> are comments.")

p("A1. Check Python (3.10 or newer)", H3)
code("""python3 --version""")
bullets([
    "Shows 3.10, 3.11, 3.12 or 3.13: continue.",
    "macOS often ships 3.9. Install a current Python: <font name='DVM'>brew install python@3.12</font> "
    "(then use <font name='DVM'>python3.12</font> in place of <font name='DVM'>python3</font> in A3), or the "
    "installer from python.org.",
    "Ubuntu/WSL: <font name='DVM'>sudo apt install python3 python3-venv</font>.",
])

p("A2. Install pdftotext (poppler)", H3)
code("""# macOS
brew install poppler
# Ubuntu / WSL
sudo apt install poppler-utils
# check
pdftotext -v""")

p("A3. Get and install the candidate", H3)
p("Download the candidate ZIP: from the GitHub Actions artifact as in G8 (unzip GitHub’s outer ZIP and use "
  "the inner <font name='DVM'>agentspell-0.1.0-&lt;sha&gt;.zip</font>), or the copy the builder sent. Then:")
code("""mkdir -p ~/agentspell-qual && cd ~/agentspell-qual
ZIP=~/Downloads/agentspell-0.1.0-<sha>.zip      # adjust the name
shasum -a 256 "$ZIP"                             # Linux/WSL: sha256sum "$ZIP"
#   -> must equal the SHA-256 in the newest PR #1 "Current candidate" comment
python3 -m zipfile -e "$ZIP" .
python3 agentspell/install.py
#   -> "verified 14 files", then "agentSpell installed: agentspell 0.1.0"
PY="$PWD/agentspell/.venv/bin/python"
AS="$PWD/agentspell/.venv/bin/agentspell"
"$AS" --version""")
p("If install.py cannot create the virtual environment on Ubuntu/WSL, install "
  "<font name='DVM'>python3-venv</font> (A1) and rerun it.", SMALL)

p("A4. Convert the papers", H3)
p("Use the same nine PHF6 PDFs as before. Plain <font name='DVM'>pdftotext</font> keeps reading order "
  "and page breaks; do <b>not</b> use <font name='DVM'>-layout</font>.")
code("""mkdir -p papers
for f in ~/path/to/PHF6-pdfs/*.pdf; do
  pdftotext "$f" "papers/$(basename "${f%.pdf}").txt"
done
ls -l papers                  # nine .txt files, none of them tiny
head -c 600 papers/<one>.txt  # readable sentences, not garbage""")
p("Spaces and parentheses in file names are fine. If a file comes out nearly empty, that PDF is a scan; "
  "leave it out and mention it in A9.", SMALL)

p("A5. Make a capped OpenRouter key and load it", H3)
steps([
    "On openrouter.ai, check you have credit (Settings → Credits). US$10 is ample.",
    "Create a new key for this trial (Settings → Keys → Create key), and set a <b>credit limit</b> on it, for "
    "example US$5. A runaway job then cannot spend more than that.",
    "Copy the key. In the terminal, type the line below, press Enter, then paste the key and press Enter. "
    "Nothing is shown while you paste; that is intended.",
])
code("""read -rs OPENROUTER_API_KEY && export OPENROUTER_API_KEY
[ -n "$OPENROUTER_API_KEY" ] && echo "key loaded" """)
p("The key lives only in this terminal session. It is never written to the job files or reports. Do not "
  "paste it into chat. If you open a new terminal later, repeat this step and redefine "
  "<font name='DVM'>PY</font> and <font name='DVM'>AS</font> from A3.", SMALL)

# ------------------------------------------------------------------------------------------
p("A6. Choose a model and one provider", H3)
p("The reviewer calls a tool, so the model must support tool calls, and OpenRouter tool turns must be "
  "pinned to one provider that supports tools. Prefer a strong general model with at least 128k context; "
  ":free variants are hidden because they are heavily rate-limited.")
code(""""$PY" agentspell/tools/qualify.py models | less      # q to quit; or | grep -i <name>""")
p("Pick a model ID from the left column (<font name='DVM'>author/slug</font>), then list its providers:")
code("""MODEL=<author/slug>
"$PY" agentspell/tools/qualify.py providers "$MODEL"
#   -> last line: "use one of: <slug>, <slug>"
PROVIDER=<one of those slugs>""")
bullets([
    "If the last line says no provider supports tools, choose another model.",
    "Prices are US$ per million tokens. Each run sends at most 12 model turns; with excerpts capped at "
    "8,000 characters a run usually stays well under 300k input tokens. At $3 per million input tokens "
    "that is under about US$1 per run, and part A is four or five runs.",
    "Prefer the visual route? <font name='DVM'>\"$AS\" ui --open</font> opens the workbench; press "
    "<b>List</b> beside Model and beside Provider (entries marked “tools”). Stop it with Ctrl-C.",
])

# ------------------------------------------------------------------------------------------
p("A7. Paired API trial (G6)", H3)
p("One command runs the packaged reviewer twice on the same papers, task, tool and limits: first without "
  "worker skills, then with quote-evidence. Each run is saved in its own job directory.")
code("""cd ~/agentspell-qual
"$PY" agentspell/tools/qualify.py api --model "$MODEL" --provider "$PROVIDER" \\
    --out qual/api-1 papers/*.txt""")
p("It prints one line per run, for example "
  "<font name='DVM'>{\"variant\": \"noskill\", \"status\": \"succeeded\", ...}</font>, then the same for "
  "<font name='DVM'>skill</font>. Each run takes one to five minutes. Rate-limit responses are retried "
  "twice automatically.", BODY)
p("Self-check", H3)
code(""""$PY" agentspell/tools/qualify.py collect --label "G6 $MODEL via $PROVIDER" \\
    --job qual/api-1/noskill --job qual/api-1/skill --out qual/report-api-1.json >/dev/null
"$PY" agentspell/tools/qualify.py check qual/report-api-1.json""")
p("It prints one line per run (status, skills, counters, quote counts), one <i>pair</i> line, and a final "
  "<b>G6: PASS</b> or <b>G6: NOT PASSED</b>.", BODY)
p("PASS means:", BODY)
bullets([
    "both runs show <b>succeeded</b>;",
    "the pair line shows every value <b>True</b> (same agent, tools, output contract and limits; the skill "
    "procedure present only in the skill run);",
    "the skill run has quotes (exact + normalised greater than 0). Report any <i>unmatched</i> or "
    "<i>dehyphenated</i> quotes; they are evidence about the model, not a runtime failure.",
])
p("If a run does not succeed, keep its directory, look up the error in the table on the next page, and "
  "run again into a <b>new</b> directory (<font name='DVM'>--out qual/api-2</font>). The tool refuses to "
  "overwrite an existing directory on purpose. Send every attempt in A9, including failed ones.", BODY)

p("A8. Developer example (G7)", H3)
p("This runs the shipped example harness the way a developer would: from a separate, empty project "
  "folder, importing the installed package. It does two independent reviews, then critiques the first.")
code("""mkdir -p ~/agentspell-qual/clean && cd ~/agentspell-qual/clean
"$PY" ../agentspell/examples/harness.py --endpoint openrouter --model "$MODEL" \\
    --provider "$PROVIDER" ../papers/*.txt | tee ../qual/harness-1.txt
cd ~/agentspell-qual""")
p("G7 passes when the first printed line shows both reviews succeeded, three sections follow "
  "(<i>first</i>, <i>second</i>, <i>critique</i>), each marked <b>succeeded</b>, and the "
  "<font name='DVM'>context:</font> line of the critique lists the papers <b>plus</b> the first review’s run ID, "
  "while the second review’s context lists only the papers. If it fails, save the output as "
  "<font name='DVM'>harness-2.txt</font> on a rerun.", BODY)

# ------------------------------------------------------------------------------------------
p("A9. Send the results", H3)
code("""cd ~/agentspell-qual
"$PY" -m zipfile -c qual-results.zip qual   # jobs, reports, harness output; no key
unset OPENROUTER_API_KEY""")
p("Then, in OpenRouter, delete or disable the trial key. Send the builder "
  "<font name='DVM'>qual-results.zip</font> with this message (fill in the brackets):")
code("""G6/G7 results for candidate <sha>: model <MODEL> via provider <PROVIDER>, OS <macOS/Linux/WSL>,
Python <version>. Attempts: <list, including failures>. Decision on the two CLI follow-ups:
<defer to 0.1.1 / fix now>. Verify the reports and job directories, record G6, G7 and G9 in
docs/STATUS.md, tick PR #1 and confirm the current candidate's payload. Do not merge or publish.""")
p("The ZIP contains paper excerpts (inside the job results) but no credentials. The builder records "
  "summaries and digests in the repository, never the excerpts.", SMALL)

p("Troubleshooting", H3)
table([
    ["What you see", "What to do"],
    ["python3 is 3.9 or older", "Install Python 3.12 (A1) and use it for install.py."],
    ["install.py: could not create a virtual environment", "Ubuntu/WSL: sudo apt install python3-venv, then rerun."],
    ["pdftotext: command not found", "Install poppler (A2)."],
    ["PreflightError mentioning provider or settings refused by modelSpell", "PROVIDER is empty or not a valid slug for this model. Redo the provider listing in A6."],
    ["Error mentioning 401, unauthorized or authentication", "The key is not loaded in this terminal or was mistyped. Redo A5."],
    ["Error mentioning 402 or credits", "Add credit or raise the key’s limit on openrouter.ai."],
    ["Error mentioning 429 or rate limit", "Wait a few minutes, then rerun into a new --out directory."],
    ["Error saying no endpoints support tools, or 404 for the model", "Choose another provider marked tools, or another model."],
    ["qualify.py prints error: model_id must have the form 'author/slug'", "MODEL is empty or mistyped; copy it from the models list."],
    ["status limit_exhausted (turns or tool calls)", "The model kept calling tools without answering. Keep it, rerun once; if it repeats, try a stronger model. Report both."],
    ["status failed, kind invalid_reply", "The model returned empty or malformed answers three times. Keep it and rerun, or change model."],
    ["exists: use a new --out", "By design: never overwrite an attempt. Use qual/api-2, api-3 and so on."],
    ["Harness prints “refused: --device-only”", "Do not pass --device-only for these public papers."],
], [62 * mm, W - 62 * mm])

# ------------------------------------------------------------------------------------------
story.append(CondPageBreak(120 * mm))
p("Part B. GitHub: settings, merge, final check, publication (G10–G12)", H2)
p("Start part B only after the builder has recorded G6, G7 and G9 and ticked them on PR #1. Use github.com in "
  "a desktop browser, or Safari with “Request Desktop Website”.")

p("B1. One-time settings", H3)
p("Protect main:", BODY)
steps([
    "Settings → Rules → Rulesets → New ruleset → New branch ruleset. Name it <i>main</i>, Enforcement "
    "<b>Active</b>, target <font name='DVM'>main</font> (Add target → Include default branch).",
    "Tick <b>Restrict deletions</b>, <b>Block force pushes</b> and <b>Require a pull request before merging</b> "
    "(required approvals 0: you are the only maintainer).",
    "Tick <b>Require status checks to pass</b>, press Add checks and add "
    "<font name='DVM'>candidate</font>, the eight <font name='DVM'>test (…)</font> checks and the four "
    "<font name='DVM'>install-matrix (…)</font> checks from PR #1. Save.",
])
p("Create the release environment:", BODY)
steps([
    "Settings → Environments → New environment, named exactly <font name='DVM'>release</font>.",
    "Tick <b>Required reviewers</b> and add alexchwong.",
    "Deployment branches and tags: <b>Selected branches and tags</b> → add rule <font name='DVM'>main</font>. Save.",
])

p("B2. Merge PR #1 (G10)", H3)
p("Merge when G1–G9 are ticked on PR #1, its checks are green on the current head, and the newest "
  "“Current candidate” comment says <i>documentation_only</i> or <i>provenance_only</i> against the qualified "
  "builds. Then:", BODY)
steps([
    "Choose <b>Create a merge commit</b> (not squash or rebase, which would split devel’s history from main’s).",
    "Confirm. <b>Do not delete the devel branch</b> if GitHub offers.",
])

p("B3. Final artifact (G11)", H3)
p("The merge starts the <font name='DVM'>main-package</font> workflow automatically: tests, one final build "
  "from the merge commit, offline install check, artifact upload. When it shows green, copy its run number "
  "from the address bar (…/actions/runs/<b>&lt;number&gt;</b>) and send the builder:", BODY)
code("""The owner merged PR #1. Verify main-package run <number>: artifact, SHA-256 sums, recorded final
commit and tree. Compare the final ZIP with the qualified candidate and say whether any
qualification must be repeated. Do not publish.""")
p("The final ZIP’s checksum differs from the candidate’s because it records the merge commit; the builder "
  "compares the package payload, which is what matters.", SMALL)

p("B4. Publish v0.1.0 (G12)", H3)
steps([
    "Only after the builder reports the final artifact verified: Actions → <b>publish</b> → <b>Run "
    "workflow</b>. Branch <i>main</i>; <i>run_id</i> = the main-package run number; <i>version</i> = "
    "<font name='DVM'>0.1.0</font>. Run.",
    "Open the waiting run → <b>Review deployments</b> → tick <i>release</i> → <b>Approve and deploy</b>.",
    "The workflow checks the run, commit, version, NEWS entry and artifact, refuses an existing tag, creates "
    "release v0.1.0 from the verified files without rebuilding, and re-downloads the public files to check "
    "their SHA-256 sums.",
    "On the Releases page confirm the ZIP, both wheels, MANIFEST.json and SHA256SUMS are attached. Tell the "
    "builder the release URL so STATUS can be closed.",
])
note("A published version is never replaced. A defect found later is fixed on devel as 0.1.1 and follows "
     "the same route.")

p("Don’t", H3)
bullets([
    "paste the API key into chat, prompts, files or reports;",
    "overwrite or delete a failed attempt;",
    "merge on a <i>payload_changed</i> verdict without repeating the listed trial;",
    "delete devel, or rerun publish for a version that already has a release.",
])

out = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/owner_release_guide.pdf")


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("DV", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, 10 * mm, "agentSpell 0.1.0 owner guide: remaining tasks (2nd edition)")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                        bottomMargin=18 * mm, title="agentSpell 0.1.0 owner guide: remaining release tasks",
                        author="Claude for alexchwong", subject="Release gates G6, G7, G9-G12")
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print(out)
