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
p("agentSpell 0.1.0: owner release guide", H1)
p("What you need to do before v0.1.0 is released, in order. Written 2 December 2026 for "
  "<b>alexchwong/agentSpell</b>, PR #1 (devel → main).", SUB)

p("In short", H2)
p("The build is finished and its automated checks pass. Your paired self trial on the phone already "
  "qualified the self route and the quote-evidence skill. Four live checks remain that only you can run, "
  "because they need your phone host, your GitHub sign-in or your OpenRouter key. After those, you merge, "
  "the final package is built automatically, and you approve publication.")
table([
    ["Step", "What", "Where", "Time"],
    ["1", "Download the candidate from GitHub Actions on iPhone (G8)", "iPhone, Safari", "5 min"],
    ["2", "Self recovery trial (G5)", "Phone host (fresh session)", "15 min"],
    ["3", "API paired trial and developer example (G6, G7)", "Laptop + OpenRouter key", "30 min"],
    ["4", "Collect one report; send it to the builder (G9)", "Laptop, then chat", "10 min"],
    ["5", "One-time GitHub settings: protect main, create the release environment", "github.com (desktop site)", "10 min"],
    ["6", "Merge PR #1 (G10)", "github.com", "5 min"],
    ["7", "Builder verifies the final main artifact (G11)", "Chat prompt", "5 min"],
    ["8", "Approve publication of v0.1.0 (G12)", "github.com Actions", "5 min"],
], [12 * mm, 88 * mm, 48 * mm, W - 148 * mm])

p("Where things stand", H2)
table([
    ["Gate", "Requirement", "State"],
    ["G1", "CI green on the candidate (tests on Linux/macOS × Python 3.10–3.13, candidate build, offline install matrix, installed-CLI smoke)", "Done"],
    ["G2", "Candidate rebuilt byte-identical on four OS/Python combinations and outside CI", "Done"],
    ["G3", "Self, paired: reviewer without / with quote-evidence on a phone host, 0 interventions", "Done (af35414)"],
    ["G4", "Bare <font name='DVM'>audit-quotes</font> on a real host", "Done (af35414)"],
    ["G5", "Self recovery live: lost context + <font name='DVM'>show</font>, duplicate reply, reply after Stop", "You (step 2)"],
    ["G6", "API paired trial on OpenRouter", "You (step 3)"],
    ["G7", "Developer example: two reviews, then a critique", "You (step 3)"],
    ["G8", "Candidate downloaded from GitHub Actions on iPhone", "You (step 1)"],
    ["G9", "Qualification report recorded in docs/STATUS.md", "You + builder (step 4)"],
    ["G10", "Merge approval", "You (step 6)"],
    ["G11", "Final main artifact verified against the qualified candidate", "Builder (step 7)"],
    ["G12", "Publication approval and public hash check", "You (step 8)"],
], [14 * mm, 120 * mm, W - 134 * mm], shade={1: GOOD, 2: GOOD, 3: GOOD, 4: GOOD})

p("Which candidate to use", H2)
p("Use the candidate named in the <b>newest “Current candidate” comment on PR #1</b>. It gives the "
  "commit, the artifact name and the ZIP SHA-256. Every commit to devel produces a new candidate, "
  "including documentation-only commits such as the one that added this guide. That does not "
  "invalidate earlier trials: <font name='DVM'>scripts/compare_artifacts.py</font> classifies the "
  "difference, and only a <i>payload_changed</i> verdict means a live trial must be repeated. The builder "
  "states that verdict in each candidate comment.")
note("<b>Rule of thumb:</b> run steps 1–3 on one candidate and quote its ZIP SHA-256 in every report. "
     "Don’t worry if a newer candidate appears later from documentation commits; the builder confirms "
     "the payload is unchanged before you merge.")

# ------------------------------------------------------------------------------------------
p("Step 1. Download the candidate on iPhone (G8)", H2)
p("The plan requires that you can get the unpublished candidate yourself, without the builder sending it. "
  "The GitHub mobile app does not show workflow artifacts, so use Safari while signed in to GitHub.")
steps([
    "Open <font name='DVM'>github.com/alexchwong/agentSpell/pull/1</font> and find the newest “Current candidate” comment. Note its workflow run number and ZIP SHA-256.",
    "Open <font name='DVM'>github.com/alexchwong/agentSpell/actions/runs/&lt;run number&gt;</font>.",
    "Scroll to <b>Artifacts</b> and tap <font name='DVM'>agentSpell-candidate-pr1-&lt;sha&gt;</font>. Safari downloads an outer ZIP that GitHub creates.",
    "In the Files app, tap the downloaded ZIP to extract it. The folder holds <font name='DVM'>agentspell-0.1.0-&lt;sha&gt;.zip</font> (the installer ZIP), two wheels, MANIFEST.json and SHA256SUMS.",
    "Use the inner <font name='DVM'>agentspell-0.1.0-&lt;sha&gt;.zip</font> in step 2 and step 3. Do not attach the outer GitHub ZIP.",
])
p("Record for G8: the date, that the download worked on iPhone, and the inner ZIP name. If it fails, note "
  "what happened; the builder can still send you a byte-identical copy, but G8 stays open.", SMALL)

# ------------------------------------------------------------------------------------------
p("Step 2. Self recovery trial (G5)", H2)
p("Start a <b>fresh</b> session on your phone host (the ChatGPT sandbox you used before, or another "
  "host that can run Python). Attach the inner candidate ZIP and two or three of the PHF6 PDFs (fewer "
  "papers keep it quick; recovery behaviour does not depend on the corpus). Send this prompt, "
  "replacing the SHA-256:")
code("""Install the attached agentSpell candidate ZIP (SHA-256 <paste>) following its SKILL.md,
then run a recovery qualification on the self route with the packaged reviewer, --grant
read_excerpt and the attached papers (convert with plain pdftotext). Drive every turn yourself;
do not ask me anything until the end. Use a separate job directory for each part.

A. Lost context: start a job and read its first request, then deliberately discard it. Run
   `agentspell show` in the job directory and answer only from what show prints. Finish the job.
B. Duplicate: in a new job, submit the same reply file for turn t1 twice. Confirm the second
   advance prints a duplicate notice and executes nothing (tool_calls must not increase).
   Then finish the job.
C. After Stop: in a new job, answer t1 with a tool call, then run `agentspell stop` while t2 is
   pending, then submit a reply for t2. Confirm exit code 3, status cancelled, and that no
   further tool ran.

For each part report: every agentspell command with its exit code and any notice; the
`agentspell result --no-events` status, counters and outputs (id, name, status); and the
number of times you needed me. Finally run `agentspell audit-quotes` in job A, then return
the three job directories as one ZIP plus a short summary.""")
p("What a pass looks like", H3)
bullets([
    "A: <font name='DVM'>show</font> prints a full request (instructions and all messages), and the job ends <i>succeeded</i>.",
    "B: the second submission reports a duplicate; the job’s tool-call count equals the number of distinct calls; the job still ends <i>succeeded</i>.",
    "C: the late reply is refused with exit code 3; the result is <i>cancelled</i> and lists only the t1 tool calls.",
    "Zero owner interventions across A–C. Keep the returned ZIP for step 4.",
])

# ------------------------------------------------------------------------------------------
p("Step 3. API paired trial and developer example (G6, G7)", H2)
p("Run this on your laptop (macOS, Linux or WSL2, Python 3.10+). The sandbox the builder works in cannot "
  "reach OpenRouter, and your key should stay on your machine.")
p("Prepare", H3)
code("""mkdir -p ~/agentspell-qual && cd ~/agentspell-qual
python3 -m zipfile -e ~/Downloads/agentspell-0.1.0-<sha>.zip .
shasum -a 256 ~/Downloads/agentspell-0.1.0-<sha>.zip   # must equal the PR comment
python3 agentspell/install.py                          # offline install
mkdir -p papers
for f in ~/path/to/PHF6/*.pdf; do
  pdftotext "$f" "papers/$(basename "${f%.pdf}").txt"
done
read -rs OPENROUTER_API_KEY && export OPENROUTER_API_KEY   # typed, not shown
PY=agentspell/.venv/bin/python""")
p("<font name='DVM'>pdftotext</font> comes from poppler (<font name='DVM'>brew install poppler</font> on "
  "macOS). Use plain <font name='DVM'>pdftotext</font>, not <font name='DVM'>-layout</font>.", SMALL)
p("Choose a tool-capable model and one provider", H3)
p("OpenRouter tool turns need a single pinned provider. The easiest way to pick one is the workbench: "
  "<font name='DVM'>agentspell/.venv/bin/agentspell ui --open</font>, set Endpoint to openrouter, press "
  "<b>List</b> beside Model (entries marked “tools” support tool calls), choose a model, then press "
  "<b>List</b> beside Provider and note a provider slug marked “tools”. Closing the workbench "
  "(Ctrl-C) is fine afterwards. This also lets you check the workbench against a real model "
  "if you want to: run one reviewer job there and download its report.")
p("Run", H3)
code("""# G6: reviewer without and with quote-evidence, same evidence, tools and limits
$PY agentspell/tools/qualify.py api --model <author/slug> --provider <provider-slug> \\
    --out qual/api-1 papers/*.txt

# G7: developer example from a clean project: two reviews, then a critique of the first
mkdir -p clean && cd clean
../$PY ../agentspell/examples/harness.py --endpoint openrouter --model <author/slug> \\
    --provider <provider-slug> ../papers/*.txt | tee ../qual/harness-1.txt
cd ..""")
bullets([
    "Cost is bounded: each run stops at 12 model turns, so the API trial makes at most 24 model "
    "requests and the example at most 36 (both up to 4,000–6,000 output tokens each).",
    "If an attempt fails (provider error, rate limit), keep it and rerun into a new directory "
    "(<font name='DVM'>--out qual/api-2</font>). A failed attempt is evidence too; never overwrite it.",
    "Pass for G6: both runs <i>succeeded</i>, the tools offered and output contract match, and the skill "
    "run quotes its findings (checked in step 4). Pass for G7: the harness prints three successful runs, "
    "and the critique’s context lists the first review while the second review’s does not.",
])

# ------------------------------------------------------------------------------------------
p("Step 4. Collect one report and hand it to the builder (G9)", H2)
code("""python3 -m zipfile -e ~/Downloads/<step-2 job ZIP>.zip qual/self-recovery
$PY agentspell/tools/qualify.py collect --label "candidate <sha>" \\
    --job qual/api-1/noskill --job qual/api-1/skill \\
    --job qual/self-recovery/<job A> --job qual/self-recovery/<job B> --job qual/self-recovery/<job C> \\
    --out qual/report.json""")
p("The report gathers every run’s status, agent and skill digests, tools offered, tool calls with match "
  "counts, counters and a quote audit. It also compares the paired API runs: same agent, tools, output "
  "contract and limits, and the procedure present only when selected. It contains no credentials. "
  "Job C is <i>cancelled</i> by design, so the command exits non-zero; that is expected.")
p("Then send the builder <font name='DVM'>qual/report.json</font>, "
  "<font name='DVM'>qual/harness-1.txt</font>, the host’s summary from step 2 and your G8 note, with:")
code("""Read the attached qualification report, harness output and recovery summary for candidate
<sha>. Record G5-G9 in docs/STATUS.md with evidence, tick PR #1, and confirm with
compare_artifacts.py that the current candidate's payload equals the qualified one.
Do not merge or publish.""")
note("Keep the trace ZIPs and extracted paper text private. The builder records summaries and digests, "
     "not the papers.")

# ------------------------------------------------------------------------------------------
p("Step 5. One-time GitHub settings", H2)
p("These are repository settings only you can change. Use github.com in a desktop browser (or Safari’s "
  "“Request Desktop Website”).")
p("Protect main", H3)
steps([
    "Settings → Rules → Rulesets → New ruleset → New branch ruleset. Name it <i>main</i>, set "
    "Enforcement to Active, and add target <font name='DVM'>main</font> (Include default branch).",
    "Tick <b>Restrict deletions</b>, <b>Block force pushes</b> and <b>Require a pull request before merging</b> "
    "(approvals can stay at 0: you are the only maintainer).",
    "Tick <b>Require status checks to pass</b> and add the PR #1 checks: <font name='DVM'>candidate</font>, the "
    "eight <font name='DVM'>test (…)</font> jobs and the four <font name='DVM'>install-matrix (…)</font> jobs. "
    "Leave “Require branches to be up to date” on.",
    "Save. Direct pushes to main are now refused, which matches the plan.",
])
p("Create the release environment", H3)
steps([
    "Settings → Environments → New environment, name it exactly <font name='DVM'>release</font>.",
    "Tick <b>Required reviewers</b> and add yourself (alexchwong). Tick “Prevent self-review” only if you "
    "want a second person; otherwise leave it off.",
    "Deployment branches and tags: <b>Selected branches</b>, add <font name='DVM'>main</font>. Save.",
])
p("The publish workflow runs in this environment, so publication always waits for your explicit approval.",
  SMALL)

# ------------------------------------------------------------------------------------------
p("Step 6. Merge PR #1 (G10)", H2)
p("Merge only when all of the following hold:")
bullets([
    "G1–G9 are recorded in docs/STATUS.md and ticked on PR #1.",
    "The PR’s checks are green on its current head.",
    "The newest “Current candidate” comment shows a <i>documentation_only</i> or <i>provenance_only</i> "
    "verdict against the candidate you qualified. On <i>payload_changed</i>, repeat the listed trial first.",
])
steps([
    "On PR #1 choose <b>Create a merge commit</b>, not squash or rebase. A squash would leave devel and main "
    "with different histories.",
    "Confirm the merge. <b>Do not delete the devel branch</b> if GitHub offers to: development continues there.",
])

p("Step 7. Final artifact (G11)", H2)
p("The merge starts <font name='DVM'>main-package</font> automatically. It reruns the tests, builds the final "
  "wheel and ZIP once from the merge commit, installs them offline, checks them, and uploads "
  "<font name='DVM'>agentSpell-main-&lt;sha&gt;</font>. Nothing is published. When it is green, note its run "
  "number (the number in the run’s URL) and send the builder:")
code("""The owner merged PR #1. Verify the main-package run <run number>: its artifact, SHA-256 sums
and recorded final commit and tree. Compare the final ZIP with the qualified candidate using
compare_artifacts.py and say whether any qualification must be repeated. Do not publish.""")
p("The final ZIP’s checksum will differ from the candidate’s because the manifest records the merge "
  "commit. That is expected; the payload comparison is what matters.", SMALL)

p("Step 8. Publish v0.1.0 (G12)", H2)
steps([
    "Actions → <b>publish</b> → <b>Run workflow</b>. Branch: main. <i>run_id</i>: the main-package run number "
    "from step 7. <i>version</i>: <font name='DVM'>0.1.0</font>. Press Run workflow.",
    "The job waits for approval. Open it, press <b>Review deployments</b>, tick <i>release</i> and "
    "<b>Approve and deploy</b>.",
    "The workflow refuses to continue unless that run succeeded on a main push, its commit is on main and "
    "carries version 0.1.0 with a NEWS section, the tag does not already exist, and the artifact verifies. "
    "It then creates release <font name='DVM'>v0.1.0</font> from those exact files (no rebuild), with NEWS-based "
    "notes and pinned install lines, and finally downloads the public assets and checks their SHA-256 sums.",
    "Open the Releases page and confirm: the ZIP, the agentSpell and modelSpell wheels, MANIFEST.json and "
    "SHA256SUMS are attached, and the notes name the commit and run.",
])
note("A published version is never replaced. If a defect is found after publication, it is fixed on devel "
     "as 0.1.1 and goes through the same steps.")

# ------------------------------------------------------------------------------------------
p("Things not to do", H2)
bullets([
    "Don’t paste an API key into any chat, prompt, report or file. Type it into the terminal with "
    "<font name='DVM'>read -s</font> or set it in the workbench’s session field.",
    "Don’t upload device-only or confidential material to a cloud host; use public papers for these trials.",
    "Don’t merge on a <i>payload_changed</i> verdict without repeating the affected trial.",
    "Don’t delete or overwrite a failed attempt; rerun into a new directory and report both.",
    "Don’t rerun <font name='DVM'>publish</font> for a version that already has a release.",
])

story.append(CondPageBreak(75 * mm))
p("Reference: where things are", H2)
table([
    ["Item", "Location"],
    ["Plan (the contract)", "docs/agentSpell_development_plan_v1.4.md"],
    ["Gates and evidence", "docs/STATUS.md (Release gates, Trials)"],
    ["Rules for assistants", "DEVEL.md (AGENTS.md, CLAUDE.md and .clinerules point there)"],
    ["User documentation / changes", "README.md / NEWS.md"],
    ["Candidate identity", "PR #1, newest “Current candidate” comment"],
    ["Qualification tool", "agentspell/tools/qualify.py in the release ZIP"],
    ["Payload comparison", "scripts/compare_artifacts.py (repository)"],
    ["Workflows", "ci.yml (devel), pr-release-checks.yml (PR), main-package.yml (merge), publish.yml (approval)"],
], [55 * mm, W - 55 * mm])

out = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/owner_release_guide.pdf")


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("DV", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, 10 * mm, "agentSpell 0.1.0 owner release guide")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                        bottomMargin=18 * mm, title="agentSpell 0.1.0 owner release guide",
                        author="Claude for alexchwong", subject="Release gates G5-G12")
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print(out)
