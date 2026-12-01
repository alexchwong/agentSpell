"""agentspell command line."""
from __future__ import annotations

import argparse
import sys

from ._version import __version__


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="agentspell")
    ap.add_argument("--version", action="version", version=f"agentspell {__version__}")
    ap.parse_args(argv)
    ap.print_help(sys.stdout)
    return 0
