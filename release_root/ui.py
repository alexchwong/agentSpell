#!/usr/bin/env python3
"""Launch the agentSpell browser workbench from this extracted release.

    python ui.py [--port N] [--workdir DIR] [--open]

Uses the environment created by install.py (./.venv); run `python install.py` first.
"""
import os
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
py = here / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
if not py.is_file():
    sys.exit("agentSpell is not installed here yet: run `python install.py` first")
raise SystemExit(subprocess.call([str(py), "-m", "agentspell", "ui", *sys.argv[1:]]))
