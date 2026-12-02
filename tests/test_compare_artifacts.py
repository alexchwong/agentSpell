"""compare_artifacts classifies provenance, documentation and payload differences."""
import io
import runpy
import zipfile

from conftest import ROOT

cmp = runpy.run_path(str(ROOT / "scripts" / "compare_artifacts.py"))["compare"]


def wheel(meta_desc=b"readme", code=b"x = 1", record=b"r1"):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("agentspell/engine.py", code)
        z.writestr("agentspell-0.1.0.dist-info/METADATA", b"Name: agentSpell\n\n" + meta_desc)
        z.writestr("agentspell-0.1.0.dist-info/RECORD", record)
    return b.getvalue()


def release(path, *, manifest=b"m1", readme=b"r", skill=b"s", whl=None):
    with zipfile.ZipFile(path, "w") as z:
        for n, d in (("MANIFEST.json", manifest), ("README.md", readme), ("SKILL.md", skill),
                     ("wheels/agentspell-0.1.0-py3-none-any.whl", whl or wheel())):
            z.writestr("agentspell/" + n, d)
    return path


def test_verdicts(tmp_path):
    a = release(tmp_path / "a.zip")
    assert cmp(a, release(tmp_path / "same.zip"))["verdict"] == "identical"
    assert cmp(a, release(tmp_path / "p.zip", manifest=b"m2", whl=wheel(record=b"r2")))["verdict"] == "provenance_only"
    d = cmp(a, release(tmp_path / "d.zip", readme=b"new", whl=wheel(meta_desc=b"new readme")))
    assert d["verdict"] == "documentation_only" and d["requalify"] == []
    s = cmp(a, release(tmp_path / "s.zip", skill=b"changed"))
    assert s["verdict"] == "payload_changed" and s["requalify"] == ["self"]
    c = cmp(a, release(tmp_path / "c.zip", whl=wheel(code=b"x = 2")))
    assert c["verdict"] == "payload_changed" and c["requalify"] == ["api", "self"]
