"""Re-launch scripts with the project virtualenv when needed.

The system Python usually does not have Flask installed. Running
``python main.py`` (or ``python dashboard.py``) should still work, so this
module re-executes the script with ``.venv/bin/python`` when Flask is missing.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
# The dashboard lives in dashboard/ inside the repo; the venv is at the root.
BASE_DIR = _HERE.parent if _HERE.name == "dashboard" else _HERE
VENV_PYTHON = BASE_DIR / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def _in_project_venv() -> bool:
    try:
        return Path(sys.prefix).resolve() == (BASE_DIR / ".venv").resolve()
    except OSError:
        return False


def ensure_venv(entrypoint: str | Path | None = None) -> None:
    """Re-exec the given script with the project venv if Flask is missing."""
    if not VENV_PYTHON.exists() or _in_project_venv():
        return
    try:
        import flask  # noqa: F401
    except ModuleNotFoundError:
        target = Path(entrypoint) if entrypoint else (BASE_DIR / "main.py")
        os.execv(
            str(VENV_PYTHON),
            [str(VENV_PYTHON), str(Path(target).resolve()), *sys.argv[1:]],
        )
