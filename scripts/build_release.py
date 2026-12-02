#!/usr/bin/env python3
"""Build and verify the agentSpell wheel and offline release ZIP (standard library only).

    python scripts/build_release.py --kind dev --smoke
    python scripts/build_release.py --kind candidate --smoke      # PR workflow
    python scripts/build_release.py --kind final --smoke          # main workflow

Steps: build the agentSpell wheel with the in-tree backend; obtain the pinned modelSpell
wheel (``--modelspell-wheel`` or download from release/modelspell.lock.json) and check its
upstream SHA-256; assemble ``agentspell/`` with SKILL.md, install.py, examples, licences,
both wheels, MANIFEST.json and SHA256SUMS; zip it reproducibly. ``--smoke`` then extracts
the ZIP into a temporary directory, runs install.py into a fresh venv with no index, and
imports the installed package from a separate project directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "_build"))
import agentspell_build as backend  # noqa: E402

FIXED_DATE = backend.FIXED_DATE
LOCK = ROOT / "release" / "modelspell.lock.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args: str) -> str | None:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:
        return None


def provenance(kind: str) -> dict:
    commit = os.environ.get("AGENTSPELL_SOURCE_SHA") or git("rev-parse", "HEAD")
    tree = git("rev-parse", "HEAD^{tree}")
    dirty = bool(git("status", "--porcelain", "--untracked-files=no"))
    prov = {
        "kind": kind,
        "commit": commit,
        "tree": tree,
        "dirty": dirty,
        "ref": os.environ.get("GITHUB_REF"),
        "pr_number": os.environ.get("AGENTSPELL_PR_NUMBER") or None,
        "pr_head_sha": os.environ.get("AGENTSPELL_PR_HEAD_SHA") or None,
        "workflow_run": os.environ.get("GITHUB_RUN_ID"),
    }
    return prov


def get_modelspell(dest: Path, given: Path | None) -> tuple[Path, dict]:
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    target = dest / lock["filename"]
    if given:
        shutil.copyfile(given, target)
    else:
        cache = ROOT / "dist" / "cache" / lock["filename"]
        if not cache.is_file() or sha256(cache) != lock["sha256"]:
            cache.parent.mkdir(parents=True, exist_ok=True)
            print(f"downloading {lock['url']}")
            with urllib.request.urlopen(lock["url"], timeout=60) as r:
                cache.write_bytes(r.read())
        shutil.copyfile(cache, target)
    actual = sha256(target)
    if actual != lock["sha256"]:
        raise SystemExit(f"modelSpell wheel digest mismatch: expected {lock['sha256']}, got {actual}")
    return target, lock


def _licence_from_wheel(wheel: Path) -> bytes:
    with zipfile.ZipFile(wheel) as zf:
        for n in zf.namelist():
            if n.endswith("LICENSE") and ".dist-info/" in n:
                return zf.read(n)
    raise SystemExit(f"no LICENSE in {wheel.name}")


def assemble(stage: Path, kind: str, ms_wheel_src: Path | None) -> tuple[Path, dict]:
    top = stage / "agentspell"
    (top / "wheels").mkdir(parents=True)
    wheel_name = backend.build_wheel(str(top / "wheels"))
    ms_wheel, lock = get_modelspell(top / "wheels", ms_wheel_src)
    for name in ("SKILL.md", "README.md", "install.py", "ui.py"):
        src = ROOT / "release_root" / name
        if src.is_file():
            shutil.copyfile(src, top / name)
    (top / "tools").mkdir()
    shutil.copyfile(ROOT / "scripts" / "qualify.py", top / "tools" / "qualify.py")
    shutil.copyfile(ROOT / "LICENSE", top / "LICENSE")
    (top / "licenses").mkdir()
    (top / "licenses" / "modelSpell-LICENSE").write_bytes(_licence_from_wheel(ms_wheel))
    res = ROOT / "agentspell" / "resources"
    for src_root, dest_root in ((res / "examples", top / "examples"),
                                (res / "agents", top / "examples" / "agents")):
        for path in sorted(src_root.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts and path.name != "__init__.py":
                out = dest_root / path.relative_to(src_root)
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, out)
    from agentspell_build import _version
    version = _version()
    files = {p.relative_to(top).as_posix(): sha256(p)
             for p in sorted(top.rglob("*")) if p.is_file()}
    manifest = {
        "format": "agentspell.release/1",
        "name": "agentSpell",
        "version": version,
        "python_requires": backend.REQUIRES_PYTHON,
        "source": provenance(kind),
        "wheels": {
            "agentspell": {"file": f"wheels/{wheel_name}", "sha256": files[f"wheels/{wheel_name}"]},
            "modelspell": {"file": f"wheels/{lock['filename']}", "version": lock["version"],
                           "sha256": lock["sha256"], "upstream_url": lock["url"]},
        },
        "files": files,
    }
    (top / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    sums = [f"{sha256(p)}  {p.relative_to(top).as_posix()}"
            for p in sorted(top.rglob("*")) if p.is_file() and p.name != "SHA256SUMS"]
    (top / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8")
    return top, manifest


def write_zip(top: Path, out: Path) -> None:
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED) as zf:
        for p in sorted(top.rglob("*")):
            if p.is_file():
                zi = zipfile.ZipInfo(("agentspell/" + p.relative_to(top).as_posix()), FIXED_DATE)
                zi.compress_type = zipfile.ZIP_STORED  # no DEFLATE: bytes must not depend on the zlib version
                zi.external_attr = (0o755 if p.suffix == ".py" else 0o644) << 16
                zf.writestr(zi, p.read_bytes())


def smoke(zip_path: Path, version: str) -> None:
    with tempfile.TemporaryDirectory(prefix="agentspell-smoke-") as tmp:
        tmp = Path(tmp)
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(tmp)
        rel = tmp / "agentspell"
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PIP_", "PYTHON"))}
        env["PIP_NO_INDEX"] = "1"
        subprocess.run([sys.executable, str(rel / "install.py"), "--venv", str(tmp / "venv")],
                       check=True, env=env, cwd=tmp)
        py = tmp / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        project = tmp / "consumer"
        project.mkdir()
        (project / "use_it.py").write_text(
            "import agentspell, modelspell\n"
            "from agentspell import Agent, run\n"
            "from agentspell.paths import example_path\n"
            "a = Agent.generic(); r = Agent.load(example_path('reviewer/AGENT.md'))\n"
            "print(agentspell.__version__, modelspell.__version__, a.id, r.id)\n"
            "assert agentspell.__file__.find('consumer') < 0\n",
            encoding="utf-8")
        out = subprocess.run([str(py), "use_it.py"], cwd=project, check=True, env=env,
                             capture_output=True, text=True).stdout.strip()
        print("third-party import:", out)
        if not out.startswith(version + " "):
            raise SystemExit(f"installed version mismatch: {out}")
        cli = subprocess.run([str(py), "-m", "agentspell", "--version"], cwd=project, env=env,
                             check=True, capture_output=True, text=True).stdout.strip()
        print("cli:", cli)
        installed_self_job(tmp, project, env)


def installed_self_job(tmp: Path, project: Path, env: dict) -> None:
    """Drive a short self job through the installed CLI, ending with a bare audit-quotes."""
    exe = tmp / "venv" / ("Scripts/agentspell.exe" if os.name == "nt" else "bin/agentspell")
    (project / "note (1).txt").write_text("PHF6 variants were found in 4 individuals.", encoding="utf-8")

    def cli(*args, cwd=project, stdin=None):
        p = subprocess.run([str(exe), *args], cwd=cwd, env=env, input=stdin, capture_output=True, text=True)
        return p.returncode, json.loads(p.stdout)

    rc, out = cli("start", "--agent", "generic", "--task", "Quote the note.", "--context", "note (1).txt",
                  "--job-dir", "job", "--host", "smoke")
    assert rc == 0 and out["status"] == "pending", out
    reply = json.dumps({"run_id": out["run_id"], "turn_id": "t1", "type": "final",
                        "text": 'Finding: "PHF6 variants were found in 4 individuals" [note (1).txt]'})
    rc, out = cli("advance", "--reply", "-", cwd=project / "job", stdin=reply)
    assert rc == 0 and out["status"] == "succeeded", out
    rc, audit = cli("audit-quotes", cwd=project / "job")
    assert rc == 0 and audit["counts"]["exact"] == 1, audit
    rc, err = cli("audit-quotes", cwd=project)
    assert rc == 2 and "error" in err, err
    print("installed self job + bare audit-quotes: OK")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=["dev", "candidate", "final"], default="dev")
    ap.add_argument("--out", type=Path, default=ROOT / "dist")
    ap.add_argument("--modelspell-wheel", type=Path)
    ap.add_argument("--smoke", action="store_true")
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="agentspell-build-") as stage:
        top, manifest = assemble(Path(stage), args.kind, args.modelspell_wheel)
        short = (manifest["source"]["commit"] or "nogit")[:7]
        dirty = "-dirty" if manifest["source"]["dirty"] else ""
        zip_path = args.out / f"agentspell-{manifest['version']}-{short}{dirty}.zip"
        write_zip(top, zip_path)
        for name in ("MANIFEST.json",):
            shutil.copyfile(top / name, args.out / name)
        wheel = top / manifest["wheels"]["agentspell"]["file"]
        shutil.copyfile(wheel, args.out / wheel.name)
        ms = top / manifest["wheels"]["modelspell"]["file"]
        shutil.copyfile(ms, args.out / ms.name)
    outer = [zip_path, args.out / wheel.name, args.out / ms.name, args.out / "MANIFEST.json"]
    (args.out / "SHA256SUMS").write_text(
        "".join(f"{sha256(p)}  {p.name}\n" for p in outer), encoding="utf-8")
    print(f"built {zip_path.name}  sha256 {sha256(zip_path)}")
    if args.smoke:
        smoke(zip_path, manifest["version"])
        print("smoke: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
