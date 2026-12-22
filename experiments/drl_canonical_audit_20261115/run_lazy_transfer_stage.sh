#!/usr/bin/env bash
set -euo pipefail
if [[ $# -ne 2 || "$1" != /* || "$2" != /* ]]; then
  echo "usage: $0 ABSOLUTE_NEW_RUN_DIRECTORY ABSOLUTE_TRANSFER_CHECKPOINT" >&2
  exit 2
fi
run_root="$1"
transfer_checkpoint="$2"
[[ ! -e "$run_root" ]] || { echo "refusing overwrite" >&2; exit 2; }
[[ -f "$transfer_checkpoint" ]] || { echo "missing transfer checkpoint" >&2; exit 2; }
project_root="$(cd "$(dirname "$0")/../.." && pwd)"
mkdir -p "$run_root"
cd "$project_root"
python -c 'import json,platform,numpy,sklearn,torch; assert torch.cuda.is_available(); print(json.dumps({"python":platform.python_version(),"numpy":numpy.__version__,"sklearn":sklearn.__version__,"torch":torch.__version__,"torch_cuda":torch.version.cuda,"gpu":torch.cuda.get_device_name(0)}))' > "$run_root/environment.json"
nvidia-smi --query-gpu=timestamp,index,name,memory.used,memory.total,utilization.gpu --format=csv -l 5 > "$run_root/gpu_monitor.csv" &
monitor_pid=$!
trap 'kill "$monitor_pid" 2>/dev/null || true' EXIT
timeout 5400 python experiments/drl_canonical_audit_20261115/train_lazy_v4_transfer.py \
  --record "$run_root/record" --canonical-validation-seed 2026111501 \
  --canonical-normalization-profile "$project_root/experiments/evaluation_alignment_20261103/snapshot/outputs/normalization_profiles/normalization_n100.json" \
  --transfer-checkpoint "$transfer_checkpoint" \
  --graph_sizes 100 --epochs 1 --epoch-size 256 --val-size 64 --batch-size 4 --pomo-size 1 \
  --embedding-dim 256 --hidden-dim 256 --n-encode-layers 6 --n-heads 8 --lr 1e-5 \
  --num-workers 4 --checkpoint-encoder --amp --amp-dtype bf16 \
  --output-root "$run_root/outputs" --save-interval 1 --log-interval 10 \
  --reject-warmup-epochs 0 --disable-rideshare-curriculum --shrink-size 16 --seed 1234 \
  --benchmark-mode --benchmark-warmup-epochs 0 --benchmark-batch-timing --benchmark-json \
  --benchmark-json-output "$run_root/benchmark.json" \
  --experiment-label canonical_n100_lazy_v4_transfer_stage \
  --single-variable-under-test legacy_weight_initialization_then_v4_finetuning \
  2>&1 | tee "$run_root/training.log"
timeout 1800 python experiments/drl_canonical_audit_20261115/evaluate_lazy_v4_canonical.py \
  --checkpoint "$run_root/outputs/pomo_n100_optimized/model_best.pt" \
  --graph-size 100 --samples 64 --seed 2026111501 --output "$run_root/audit" \
  --device cuda:0 --timeout 1750 2>&1 | tee "$run_root/audit.log"
python experiments/drl_canonical_audit_20261115/verify_lazy_transfer_stage.py "$run_root"
