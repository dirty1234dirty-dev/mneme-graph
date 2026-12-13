#!/usr/bin/env python3
"""Launcher for the MnemeGraph CLI from a cloned checkout."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mneme_graph.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
