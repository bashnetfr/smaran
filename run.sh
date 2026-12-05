#!/usr/bin/env bash
# Start the Memory Cue Glasses caregiver dashboard (lives in dashboard/).
set -euo pipefail
cd "$(dirname "$0")"

if [ -x .venv/bin/python ]; then
  exec .venv/bin/python dashboard/main.py "$@"
fi

exec python3 dashboard/main.py "$@"
