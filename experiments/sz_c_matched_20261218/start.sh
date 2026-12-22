set -eu
cd "$(dirname "$0")"
test ! -f lock.sha256
test -s sample.pt
test -s pilot_replay/6.gz
shasum -a 256 PROTOCOL.md generate.py sample.pt trial.py crosscheck.py start.sh ../sz_no_lns_20261218/run_zero.py ../../state_mcvrptw_v2.py ../../nets/attention_model.py ../../problem_mcvrptw_v2.py ../sz_confirm_20261218/locked.sha256 ../sz_confirm_20261218/replay.sha256 ../wtc_fair_20261214/generate.py ../shenzhen_real_road_20261112/prepare_road_native_pool.py ../shenzhen_real_road_20261112/road_native_training_pool_v3_merged_n512.pt > lock.sha256
python -B trial.py formal > formal.log 2>&1
python -B crosscheck.py > crosscheck.log 2>&1
