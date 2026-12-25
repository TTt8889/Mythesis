#!/usr/bin/env python3
"""Legacy CLI: listing/reporting available; execution retired pending Docker integration."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from skill_inject_local.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
