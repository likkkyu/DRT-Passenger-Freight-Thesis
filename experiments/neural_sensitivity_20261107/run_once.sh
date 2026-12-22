#!/usr/bin/env bash
set -euo pipefail
cd /Users/researcher/Downloads/project-vrp-v6-4-main
task=experiments/neural_sensitivity_20261107
run="$task/window_v1"
python - <<'PY'
import json
from pathlib import Path
p=Path('experiments/neural_sensitivity_20261107')
assert json.loads((p/'preflight_v1/REVIEW.json').read_text())['status']=='passed'
assert json.loads((p/'window_v1/NESTED_FEASIBILITY_CHECK.json').read_text())['status']=='passed'
PY
mkdir "$run/run_once_lock"
date -u '+%Y-%m-%dT%H:%M:%SZ' > "$run/start_utc.txt"
trap 'result=$?; printf "%s\n" "$result" > "$run/exit_status.txt"' EXIT
for label in tw05 tw15; do
  python experiments/evaluation_alignment_20261103/cpu_entry.py "$task/evaluate_learned.py" \
    --scenario "$run/$label.pt" --output "$run/${label}_neural" \
    --guard fast --depot native --plan "$run/${label}_plan.json" --timeout 1800
  python experiments/evaluation_alignment_20261103/cpu_entry.py "$task/evaluate_lns.py" \
    --plan "$run/${label}_plan.json" --output "$run/${label}_lns"
done
python experiments/evaluation_alignment_20261103/cpu_entry.py "$task/analyze.py"
