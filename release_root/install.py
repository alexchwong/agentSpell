#!/usr/bin/env python3
"""Install agentSpell from this extracted release directory (standard library only).

    python install.py                 # verify, create ./.venv here, install offline
    python install.py --venv DIR      # put the environment somewhere else
    python install.py --into-current  # install into the running interpreter instead
    python install.py --check-only    # verify checksums and stop

No compiler, network lookup or API credential is needed: pip installs only the wheels
in ./wheels (``--no-index``). On success the script prints the interpreter and the
runnable ``agentspell`` command.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _fail(msg: str) -> "None":
    print(f"install.py: ERROR: {msg}", file=sys.stderr)
    raise SystemExit(1)


def verify() -> dict:
    sums = HERE / "SHA256SUMS"
    manifest = HERE / "MANIFEST.json"
    if not sums.is_file() or not manifest.is_file():
        _fail("SHA256SUMS or MANIFEST.json missing: is this an extracted agentSpell release?")
    count = 0
    for line in sums.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, name = line.split(None, 1)
        name = name.lstrip("*").strip()
        path = (HERE / name).resolve()
        if HERE not in path.parents:
            _fail(f"SHA256SUMS names a path outside the release: {name}")
        if not path.is_file():
            _fail(f"missing file listed in SHA256SUMS: {name}")
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != digest:
            _fail(f"checksum mismatch for {name}: expected {digest}, got {actual}")
        count += 1
    data = json.loads(manifest.read_text(encoding="utf-8"))
    print(f"verified {count} files (agentSpell {data.get('version')}, "
          f"source {str(data.get('source', {}).get('commit'))[:12]})")
    return data


def _venv_python(venv: Path) -> Path:
    if os.name == "nt":
        return venv / "Scripts" / "python.exe"
    return venv / "bin" / "python"


def _venv_command(venv: Path) -> Path:
    if os.name == "nt":
        return venv / "Scripts" / "agentspell.exe"
    return venv / "bin" / "agentspell"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--venv", type=Path, default=HERE / ".venv",
                    help="virtual environment to create or reuse (default: .venv beside this script)")
    ap.add_argument("--into-current", action="store_true",
                    help="install into the interpreter running this script instead of a venv")
    ap.add_argument("--break-system-packages", action="store_true",
                    help="pass --break-system-packages to pip (only with --into-current)")
    ap.add_argument("--check-only", action="store_true", help="verify checksums only")
    args = ap.parse_args(argv)

    if sys.version_info < (3, 10):
        _fail(f"Python 3.10+ is required; this is {sys.version.split()[0]}")
    data = verify()
    if args.check_only:
        return 0
    version = data["version"]
    wheels = HERE / "wheels"

    if args.into_current:
        python = Path(sys.executable)
        command = None
    else:
        venv = args.venv.expanduser().resolve()
        python = _venv_python(venv)
        if not python.is_file():
            import venv as _venv
            try:
                _venv.EnvBuilder(with_pip=True, clear=False).create(str(venv))
            except Exception as exc:  # ensurepip missing on some system Pythons
                _fail(f"could not create a virtual environment at {venv} ({exc}). "
                      "Install your platform's venv/ensurepip package, or rerun with --into-current.")
        command = _venv_command(venv)

    cmd = [str(python), "-m", "pip", "install", "--no-index", "--find-links", str(wheels),
           "--disable-pip-version-check", "--no-input", f"agentSpell=={version}"]
    if args.into_current and args.break_system_packages:
        cmd.append("--break-system-packages")
    print("running:", " ".join(cmd))
    proc = subprocess.run(cmd)
    if proc.returncode != 0:
        _fail("pip install failed (see output above)")

    check = subprocess.run([str(python), "-m", "agentspell", "--version"], capture_output=True, text=True)
    if check.returncode != 0:
        _fail(f"installed package does not run: {check.stderr.strip()}")
    print()
    print(f"agentSpell installed: {check.stdout.strip()}")
    print(f"interpreter: {python}")
    if command is not None:
        print(f"command:     {command}")
    else:
        print(f"command:     {python} -m agentspell")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
