"""In-tree PEP 517 build backend for agentSpell (standard library only).

Builds a reproducible pure-Python wheel and sdist without fetching any build
requirement, so ``pip install .`` and the release builder work offline.
Metadata is defined below; the version comes from ``agentspell/_version.py``.
"""
from __future__ import annotations

import base64
import hashlib
import io
import os
import re
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "agentspell"
DIST = "agentSpell"
FIXED_DATE = (2020, 2, 2, 0, 0, 0)
FIXED_EPOCH = 1580601600
SDIST_FILES = ("pyproject.toml", "README.md", "LICENSE", "_build/agentspell_build.py")


def _version() -> str:
    text = (ROOT / PACKAGE / "_version.py").read_text(encoding="utf-8")
    m = re.search(r'^__version__\s*=\s*"([^"]+)"', text, re.M)
    if not m:
        raise RuntimeError("agentspell/_version.py has no __version__")
    return m.group(1)


# Project metadata lives here, not in pyproject.toml, so Python 3.10 needs no TOML parser.
SUMMARY = "Run one agent on one assignment, through modelSpell or the active coding assistant (self)."
REQUIRES_PYTHON = ">=3.10"
DEPENDENCIES = ("modelSpell==0.4.1",)
SCRIPTS = {"agentspell": "agentspell.cli:main"}


def _metadata() -> str:
    lines = [
        "Metadata-Version: 2.1",
        f"Name: {DIST}",
        f"Version: {_version()}",
        f"Summary: {SUMMARY}",
        f"Requires-Python: {REQUIRES_PYTHON}",
        "License: MIT",
    ]
    for dep in DEPENDENCIES:
        lines.append(f"Requires-Dist: {dep}")
    lines.append("Description-Content-Type: text/markdown")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    return "\n".join(lines) + "\n\n" + readme


def _entry_points() -> str:
    body = "".join(f"{k} = {v}\n" for k, v in sorted(SCRIPTS.items()))
    return "[console_scripts]\n" + body


def _package_files() -> list[Path]:
    files = []
    for path in sorted((ROOT / PACKAGE).rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
            files.append(path)
    return files


def _record_line(name: str, data: bytes) -> str:
    digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
    return f"{name},sha256={digest},{len(data)}"


def _write_wheel(wheel_directory: str, extra: dict[str, bytes] | None = None,
                 include_package: bool = True) -> str:
    version = _version()
    name = f"{PACKAGE}-{version}-py3-none-any.whl"
    info = f"{PACKAGE}-{version}.dist-info"
    entries: list[tuple[str, bytes]] = []
    if include_package:
        for path in _package_files():
            entries.append((path.relative_to(ROOT).as_posix(), path.read_bytes()))
    for arc, data in sorted((extra or {}).items()):
        entries.append((arc, data))
    entries.append((f"{info}/METADATA", _metadata().encode("utf-8")))
    entries.append((f"{info}/WHEEL", (
        "Wheel-Version: 1.0\nGenerator: agentspell_build\nRoot-Is-Purelib: true\nTag: py3-none-any\n"
    ).encode()))
    ep = _entry_points()
    if ep:
        entries.append((f"{info}/entry_points.txt", ep.encode()))
    entries.append((f"{info}/licenses/LICENSE", (ROOT / "LICENSE").read_bytes()))
    record = [_record_line(a, d) for a, d in entries] + [f"{info}/RECORD,,"]
    entries.append((f"{info}/RECORD", ("\n".join(record) + "\n").encode()))
    out = Path(wheel_directory) / name
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED) as zf:
        for arc, data in entries:
            zi = zipfile.ZipInfo(arc, FIXED_DATE)
            zi.compress_type = zipfile.ZIP_STORED  # no DEFLATE: bytes must not depend on the zlib version
            zi.external_attr = 0o644 << 16
            zf.writestr(zi, data)
    return name


# PEP 517 hooks -------------------------------------------------------------

def get_requires_for_build_wheel(config_settings=None):
    return []


def get_requires_for_build_sdist(config_settings=None):
    return []


def get_requires_for_build_editable(config_settings=None):
    return []


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    return _write_wheel(wheel_directory)


def build_editable(wheel_directory, config_settings=None, metadata_directory=None):
    pth = (str(ROOT) + os.linesep).encode()
    return _write_wheel(wheel_directory, extra={"_agentspell_editable.pth": pth},
                        include_package=False)


def build_sdist(sdist_directory, config_settings=None):
    version = _version()
    base = f"{PACKAGE}-{version}"
    out = Path(sdist_directory) / f"{base}.tar.gz"
    paths = [ROOT / p for p in SDIST_FILES] + _package_files()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz", format=tarfile.PAX_FORMAT) as tf:
        pkg_info = _metadata().encode("utf-8")
        for arc, data in [(f"{base}/PKG-INFO", pkg_info)] + [
            (f"{base}/{p.relative_to(ROOT).as_posix()}", p.read_bytes()) for p in paths
        ]:
            ti = tarfile.TarInfo(arc)
            ti.size = len(data)
            ti.mtime = FIXED_EPOCH
            ti.mode = 0o644
            tf.addfile(ti, io.BytesIO(data))
    out.write_bytes(buf.getvalue())
    return out.name
