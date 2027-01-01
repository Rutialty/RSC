"""Resource path helper supporting both source runs and PyInstaller bundles."""

from __future__ import annotations

import sys
from pathlib import Path


def resource_path(relative: str) -> Path:
    """Resolve an asset path in source checkout or PyInstaller _MEIPASS bundle."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass is not None:
        return Path(meipass) / relative
    # Project root is parent of sens_calc/
    return Path(__file__).resolve().parent.parent / relative
