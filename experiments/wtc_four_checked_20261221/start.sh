#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
entry=experiments/wtc_four_checked_20261221
if [ "${1:-}" = setup ]; then
    python3 -m venv .venv-wtc
    .venv-wtc/bin/python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0
    .venv-wtc/bin/python -m pip install -r "$entry/requirements.txt"
    exit
fi
if [ -n "${WTC_PYTHON:-}" ]; then py="$WTC_PYTHON"
elif [ -x .venv-wtc/bin/python ]; then py=.venv-wtc/bin/python
elif [ -x /opt/anaconda3/bin/python3 ]; then py=/opt/anaconda3/bin/python3
else py=python3
fi
exec "$py" -B -u "$entry/run.py" "$@"
