import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

RES = ROOT / "agentspell" / "resources"
REVIEWER = RES / "examples" / "reviewer" / "AGENT.md"
QUOTE = RES / "examples" / "skills" / "quote-evidence" / "SKILL.md"

PAPER = ("PHF6 mutations were detected in 3% of individuals with clonal haematopoiesis. "
         "Carriers showed a modestly increased risk of myeloid neoplasm. "
         "The cohort was small and follow-up limited.")


@pytest.fixture
def paper():
    from agentspell import Document
    return Document("phf6-paper.md", PAPER)


def write(p: Path, text: str) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p
