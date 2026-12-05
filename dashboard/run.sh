#!/usr/bin/env bash
# Start the Smaran caregiver dashboard.
set -euo pipefail
cd "$(dirname "$0")"

if [ -x .venv/bin/python ]; then
  exec .venv/bin/python main.py "$@"
fi

exec python3 main.py "$@"
