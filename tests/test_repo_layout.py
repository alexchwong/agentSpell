from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_handoff_files_present():
    for rel in ("AGENTS.md", "CLAUDE.md", "docs/STATUS.md",
                "docs/agentSpell_development_plan_v1.4.md"):
        assert (ROOT / rel).is_file(), rel
