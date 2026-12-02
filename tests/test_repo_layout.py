from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_handoff_files_present():
    for rel in ("AGENTS.md", "CLAUDE.md", ".clinerules", "DEVEL.md", "NEWS.md", "README.md",
                "docs/STATUS.md", "docs/agentSpell_development_plan_v1.4.md"):
        assert (ROOT / rel).is_file(), rel


def test_news_bullets_are_short_and_version_matches():
    import re
    text = (ROOT / "NEWS.md").read_text()
    version = re.search(r'"([^"]+)"', (ROOT / "agentspell" / "_version.py").read_text()).group(1)
    assert re.search(r"^## (\S+)", text, re.M).group(1) == version
    for line in text.splitlines():
        if line.startswith("- "):
            assert len(line[2:].split()) <= 20, line
