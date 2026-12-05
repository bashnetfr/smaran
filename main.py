"""Entry point for Personal Memory Cue Glasses.

Starts the local caregiver dashboard. If launched with a Python that does not
have the project's dependencies, it re-launches itself with .venv/bin/python.
"""

from pathlib import Path

from bootstrap import ensure_venv

ensure_venv(Path(__file__))

from dashboard import main  # noqa: E402

if __name__ == "__main__":
    main()
