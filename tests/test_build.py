"""Milestone 1: the in-tree backend builds a correct wheel; the installer verifies checksums."""
import hashlib
import importlib.util
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "_build"))
import agentspell_build as backend  # noqa: E402


def test_wheel_contents_and_metadata(tmp_path):
    name = backend.build_wheel(str(tmp_path))
    wheel = tmp_path / name
    with zipfile.ZipFile(wheel) as zf:
        names = zf.namelist()
        meta = zf.read(f"agentspell-{backend._version()}.dist-info/METADATA").decode()
        eps = zf.read(f"agentspell-{backend._version()}.dist-info/entry_points.txt").decode()
    assert all(n.startswith(("agentspell/", "agentspell-")) for n in names), names
    assert not any("__pycache__" in n or n.startswith("tests/") for n in names)
    assert "agentspell/__init__.py" in names
    assert "Requires-Dist: modelSpell==0.4.1" in meta
    assert "agentspell = agentspell.cli:main" in eps


def test_wheel_is_reproducible(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    na = backend.build_wheel(str(a))
    nb = backend.build_wheel(str(b))
    assert (a / na).read_bytes() == (b / nb).read_bytes()


def test_lock_matches_backend_pin():
    import json
    lock = json.loads((ROOT / "release" / "modelspell.lock.json").read_text())
    assert f"modelSpell=={lock['version']}" in backend.DEPENDENCIES
    assert len(lock["sha256"]) == 64


def _load_installer():
    spec = importlib.util.spec_from_file_location("as_install", ROOT / "release_root" / "install.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_installer_rejects_tampered_file(tmp_path, monkeypatch):
    inst = _load_installer()
    (tmp_path / "a.txt").write_text("hello")
    (tmp_path / "MANIFEST.json").write_text('{"version": "0.1.0", "source": {"commit": "x"}}')
    digest = hashlib.sha256(b"hello").hexdigest()
    mdig = hashlib.sha256((tmp_path / "MANIFEST.json").read_bytes()).hexdigest()
    (tmp_path / "SHA256SUMS").write_text(f"{digest}  a.txt\n{mdig}  MANIFEST.json\n")
    monkeypatch.setattr(inst, "HERE", tmp_path.resolve())
    assert inst.verify()["version"] == "0.1.0"
    (tmp_path / "a.txt").write_text("tampered")
    try:
        inst.verify()
    except SystemExit as e:
        assert e.code == 1
    else:
        raise AssertionError("tampered file accepted")


def test_cli_version():
    out = subprocess.run([sys.executable, "-m", "agentspell", "--version"], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout
    assert out.strip() == f"agentspell {backend._version()}"


def test_operator_skill_frontmatter():
    from agentspell.skills import WorkerSkill
    s = WorkerSkill.from_bytes((ROOT / "release_root" / "SKILL.md").read_bytes(), label="SKILL.md")
    assert s.name == "agentspell" and "self" in s.description
