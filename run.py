#!/usr/bin/env python3
"""Convenience entry point for development.

Adds ``src/`` to sys.path so ``python run.py`` works without installing.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from windowsisland.app import run  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(run())
