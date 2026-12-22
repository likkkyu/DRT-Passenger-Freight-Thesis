#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "usage: $0 ABSOLUTE_NEW_RUN_DIRECTORY ABSOLUTE_N100_CHECKPOINT" >&2
  exit 2
fi
run_root="$1"
checkpoint="$2"
[[ "$run_root" = /* && "$checkpoint" = /* ]] || { echo "absolute paths required" >&2; exit 2; }
[[ ! -e "$run_root" && -f "$checkpoint" ]] || { echo "run exists or checkpoint missing" >&2; exit 2; }
expected_checkpoint_sha="c1d89b56a86815a9fd7ff0d027ce1b39b1677d1a60b28fb4fc42a1c4ffebea3e"
observed_checkpoint_sha="$(shasum -a 256 "$checkpoint" | awk '{print $1}')"
[[ "$observed_checkpoint_sha" = "$expected_checkpoint_sha" ]] || { echo "diagnostic checkpoint hash mismatch" >&2; exit 2; }

project_root="$(cd "$(dirname "$0")/../.." && pwd)"
mkdir -p "$run_root"
cd "$project_root"
python experiments/drl_canonical_audit_20261115/verify_lazy_sources.py
python -c 'import json,platform,numpy,sklearn,torch; assert torch.cuda.is_available(); print(json.dumps({"python":platform.python_version(),"numpy":numpy.__version__,"sklearn":sklearn.__version__,"torch":torch.__version__,"cuda":torch.version.cuda,"gpu":torch.cuda.get_device_name(0),"gpu_memory_gib":round(torch.cuda.get_device_properties(0).total_memory/2**30,2)}))' > "$run_root/environment.json"
nvidia-smi --query-gpu=timestamp,index,name,memory.used,memory.total,utilization.gpu,utilization.memory --format=csv -l 5 > "$run_root/gpu_monitor.csv" &
monitor_pid=$!
trap 'kill "$monitor_pid" 2>/dev/null || true' EXIT

timeout 900 python experiments/drl_canonical_audit_20261115/profile_admission_overhead.py \
  --checkpoint "$checkpoint" --mode canonical --seed 2026111501 \
  --output "$run_root/forward_v3.json" --timeout 850 2>&1 | tee "$run_root/forward_v3.log"

timeout 600 python experiments/drl_canonical_audit_20261115/profile_admission_overhead.py \
  --checkpoint "$checkpoint" --mode lazy_v4 --seed 2026111501 \
  --output "$run_root/forward_lazy_v4.json" --timeout 550 2>&1 | tee "$run_root/forward_lazy_v4.log"

timeout 1200 python experiments/drl_canonical_audit_20261115/train_lazy_v4.py \
  --record "$run_root/record" \
  --canonical-validation-seed 2026111501 \
  --canonical-normalization-profile "$project_root/experiments/evaluation_alignment_20261103/snapshot/outputs/normalization_profiles/normalization_n100.json" \
  --graph_sizes 100 --epochs 1 --epoch-size 4 --val-size 1 --batch-size 4 --pomo-size 1 \
  --embedding-dim 256 --hidden-dim 256 --n-encode-layers 6 --n-heads 8 --lr 3e-5 \
  --num-workers 4 --checkpoint-encoder --amp --amp-dtype bf16 \
  --output-root "$run_root/outputs" --save-interval 1 --log-interval 1 \
  --reject-warmup-epochs 0 --disable-rideshare-curriculum --shrink-size 16 --seed 1234 \
  --benchmark-mode --benchmark-warmup-epochs 0 --benchmark-batch-timing --benchmark-json \
  --benchmark-json-output "$run_root/benchmark.json" \
  --experiment-label canonical_n100_lazy_v4_speed_gate \
  --single-variable-under-test lazy_certificate_policy_v4 \
  2>&1 | tee "$run_root/training.log"

timeout 600 python experiments/drl_canonical_audit_20261115/evaluate_lazy_v4_canonical.py \
  --checkpoint "$run_root/outputs/pomo_n100_optimized/model_best.pt" \
  --graph-size 100 --samples 1 --seed 2026111501 --output "$run_root/audit" \
  --device cuda:0 --timeout 550 2>&1 | tee "$run_root/audit.log"

python experiments/drl_canonical_audit_20261115/verify_lazy_speed_gate.py "$run_root"

