#!/usr/bin/env bash
set -euo pipefail
cd /Users/researcher/Downloads/project-vrp-v6-4-main
task=experiments/neural_confirmation_20261107
run="$task/confirmation_v1"
mkdir "$run/run_once_lock"
date -u '+%Y-%m-%dT%H:%M:%SZ' > "$run/start_utc.txt"
trap 'result=$?; printf "%s\n" "$result" > "$run/exit_status.txt"' EXIT
python experiments/evaluation_alignment_20261103/cpu_entry.py "$task/evaluate_neural.py" \
  --scenario "$run/common_n50_seed20711369.pt" --output "$run/neural" \
  --guard fast --depot native --plan "$run/plan.json" --timeout 1800
python experiments/evaluation_alignment_20261103/cpu_entry.py "$task/evaluate_controls.py" \
  --plan "$run/plan.json" --output "$run/controls"
python "$task/analyze.py"
