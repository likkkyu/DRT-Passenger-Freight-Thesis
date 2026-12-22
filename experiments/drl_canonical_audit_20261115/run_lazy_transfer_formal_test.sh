#!/usr/bin/env bash
set -euo pipefail
if [[ "${LAZY_FORMAL_TEST_INNER:-0}" != 1 ]]; then
  LAZY_FORMAL_TEST_INNER=1 timeout 3600 bash "$0" "$@"
  exit $?
fi
if [[ $# -ne 1 || "$1" != /* ]]; then
  echo "usage: $0 ABSOLUTE_EXISTING_FORMAL_ROOT" >&2
  exit 2
fi
formal_root="$1"
project_root="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$project_root"
python experiments/drl_canonical_audit_20261115/verify_lazy_sources.py
python experiments/drl_canonical_audit_20261115/verify_lazy_formal_sources.py
python - "$formal_root" <<'PY'
import hashlib,json,pathlib,sys
root=pathlib.Path(sys.argv[1]); frozen=json.loads((root/'FROZEN_CHECKPOINTS.json').read_text())
assert frozen['status']=='frozen_before_final_test' and frozen['final_dataset_seed']==2026111901 and frozen['final_instances']==100
for row in frozen['checkpoints']:
    path=pathlib.Path(row['path']); assert path.is_file()
    assert hashlib.sha256(path.read_bytes()).hexdigest()==row['sha256']
print('FROZEN CHECKPOINT HASHES VERIFIED')
PY
for seed in 314159 271828 161803; do
  run_root="$formal_root/seed_$seed"
  [[ ! -e "$run_root/final_test" ]] || { echo "refusing existing final test for seed $seed" >&2; exit 2; }
  timeout 1200 python experiments/drl_canonical_audit_20261115/evaluate_lazy_v4_canonical.py \
    --checkpoint "$run_root/outputs/pomo_n100_optimized/model_best.pt" \
    --graph-size 100 --samples 100 --seed 2026111901 --output "$run_root/final_test" \
    --device cuda:0 --timeout 1150 2>&1 | tee "$run_root/final_test.log"
done
python experiments/drl_canonical_audit_20261115/analyze_lazy_transfer_formal.py "$formal_root"
