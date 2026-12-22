#!/usr/bin/env bash
set -euo pipefail
if [[ "${LAZY_FORMAL_TRAIN_INNER:-0}" != 1 ]]; then
  LAZY_FORMAL_TRAIN_INNER=1 timeout 12600 bash "$0" "$@"
  exit $?
fi
if [[ $# -ne 2 || "$1" != /* || "$2" != /* ]]; then
  echo "usage: $0 ABSOLUTE_NEW_FORMAL_ROOT ABSOLUTE_TRANSFER_CHECKPOINT" >&2
  exit 2
fi
formal_root="$1"
transfer_checkpoint="$2"
[[ ! -e "$formal_root" ]] || { echo "refusing overwrite" >&2; exit 2; }
[[ -f "$transfer_checkpoint" ]] || { echo "missing transfer checkpoint" >&2; exit 2; }
project_root="$(cd "$(dirname "$0")/../.." && pwd)"
mkdir -p "$formal_root"
cd "$project_root"
python experiments/drl_canonical_audit_20261115/verify_lazy_sources.py
python experiments/drl_canonical_audit_20261115/verify_lazy_formal_sources.py
python -c 'import json,platform,numpy,sklearn,torch; assert torch.cuda.is_available(); print(json.dumps({"python":platform.python_version(),"numpy":numpy.__version__,"sklearn":sklearn.__version__,"torch":torch.__version__,"torch_cuda":torch.version.cuda,"gpu":torch.cuda.get_device_name(0),"gpu_memory_gib":round(torch.cuda.get_device_properties(0).total_memory/2**30,2)}))' > "$formal_root/environment.json"
nvidia-smi --query-gpu=timestamp,index,name,memory.used,memory.total,utilization.gpu --format=csv -l 5 > "$formal_root/gpu_monitor.csv" &
monitor_pid=$!
trap 'kill "$monitor_pid" 2>/dev/null || true' EXIT
for seed in 314159 271828 161803; do
  run_root="$formal_root/seed_$seed"
  mkdir -p "$run_root"
  timeout 3000 python experiments/drl_canonical_audit_20261115/train_lazy_v4_transfer.py \
    --record "$run_root/record" --canonical-validation-seed 2026111501 \
    --canonical-normalization-profile "$project_root/experiments/evaluation_alignment_20261103/snapshot/outputs/normalization_profiles/normalization_n100.json" \
    --transfer-checkpoint "$transfer_checkpoint" \
    --graph_sizes 100 --epochs 1 --epoch-size 256 --val-size 64 --batch-size 4 --pomo-size 1 \
    --embedding-dim 256 --hidden-dim 256 --n-encode-layers 6 --n-heads 8 --lr 1e-5 \
    --num-workers 4 --checkpoint-encoder --amp --amp-dtype bf16 \
    --output-root "$run_root/outputs" --save-interval 1 --log-interval 10 \
    --reject-warmup-epochs 0 --disable-rideshare-curriculum --shrink-size 16 --seed "$seed" \
    --experiment-label "canonical_n100_lazy_v4_formal_seed_$seed" \
    --single-variable-under-test formal_finetuning_seed \
    2>&1 | tee "$run_root/training.log"
  timeout 1200 python experiments/drl_canonical_audit_20261115/evaluate_lazy_v4_canonical.py \
    --checkpoint "$run_root/outputs/pomo_n100_optimized/model_best.pt" \
    --graph-size 100 --samples 64 --seed 2026111501 --output "$run_root/validation_audit" \
    --device cuda:0 --timeout 1150 2>&1 | tee "$run_root/validation_audit.log"
  python experiments/drl_canonical_audit_20261115/verify_lazy_transfer_formal_seed.py "$run_root" --seed "$seed"
done
python experiments/drl_canonical_audit_20261115/freeze_lazy_transfer_formal.py "$formal_root"
