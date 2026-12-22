set -eu
test -s sample.pt && test -x plan
test "$(ls dev/*.json | wc -l | tr -d ' ')" = 3
python -B stage2.py > smoke2.log 2>&1
shasum -a 256 protocol.md stage1.py inspect_bridge.py pilot.py new_sample.py plan ../sz_replan_20261212/plan.cpp ../wtc_fair_20261214/{independent,replay}.py ../dynamic_calibrated_20261212/{simulate.py,search.dylib} ../shenzhen_real_road_20261112/road_native_model_lock_v1.json sample.pt ../reject_ablation_20261029/depot_noop.py >locked.sha256
python -B stage1.py formal > stage1.log 2>&1
shasum -a 256 stage2.py plans/*.json >replay.sha256
python -B stage2.py formal > stage2.log 2>&1
