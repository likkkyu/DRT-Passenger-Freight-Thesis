"""Recheck route-level agreement on unchanged, locally archived test inputs."""
import argparse
import hashlib
import json
from pathlib import Path

import torch
from validated_audit import ROOT, audit, audit_routes, validate_sample


def read(path):
    return json.loads(path.read_text())


def load(path):
    return torch.load(path, map_location="cpu", weights_only=False)


def cfg(cap):
    return dict(start=10., end=16., area=10., speed=25., trip=3., service=.05,
                ride=70/60, excess=.5, max_open=6, min_dispatch=4,
                hard_cargo=True, vehicles=cap)


def compare(sample, record, cap):
    actual = audit(sample, record["actions"], cfg(cap))
    expected = record["audit"]
    if actual != expected or actual["violations"] or actual["unfulfilled"]:
        raise AssertionError((actual, expected))


def run():
    counts = {}
    grid = ROOT / "experiments/neural_sensitivity_20261107/grid_formal_20261123"
    protocol = read(grid / "protocol.json")
    grid_count = 0
    for ratio, cap in protocol["cells"]:
        directory = grid / f"p{ratio}_k{cap}"
        data = load(directory / "scenarios.pt")
        rows = read(directory / "results.json")
        assert len(data) == len(rows) == 32
        for sample, row in zip(data, rows, strict=True):
            assert len(row["neural"]) == 3
            for result in [*row["neural"].values(), row["insertion"]]:
                for phase in ("raw", "hybrid"):
                    compare(sample, result[phase], cap)
                    grid_count += 1
    counts["grid_static_routes"] = grid_count
    assert grid_count == 3328
    base = ROOT / "experiments/neural_confirmation_20261107/confirmation_v1"
    data = load(base / "common_n50_seed20711369.pt")["data"]
    plan = read(base / "plan.json")
    assert len(data) == 32
    count = 0
    for model in plan["models"]:
        rows = read(base / "neural" / f"{model['policy']}_{model['seed']}.json")["rows"]
        assert len(rows) == len(data)
        for sample, row in zip(data, rows, strict=True):
            compare(sample, row, 9)
            compare(sample, row["hybrid"], 9)
            count += 2
    for i, sample in enumerate(data):
        row = read(base / "controls" / f"instance_{i}.json")
        for phase in ("initial", "short", "strong"):
            compare(sample, row[phase], 9)
            count += 1
    counts["confirmation_static_routes"] = count
    assert count == 480
    road = ROOT / "experiments/shenzhen_real_road_20261112"
    road_data = load(road / "road_native_formal_test_v1_seed2026111401_n128.pt")["data"]
    assert len(road_data) == 128
    road_cfg = plan["physical_config"]
    road_count = 0
    for i, sample in enumerate(road_data):
        validate_sample(sample, road=True)
        for seed in (1234, 4321, 8765):
            directory = road / f"road_native_formal_test_v1_neural_lns3s_model{seed}_search1234"
            record = read(directory / f"instance_{i:03d}.json")["neural"]
            actual = audit_routes(sample, record["routes"], road_cfg)
            assert actual == record["audit"] and actual["valid"], (i, seed, actual)
            road_count += 1
    counts["road_scenarios_validated"] = len(road_data)
    counts["road_neural_raw_routes"] = road_count
    assert road_count == 384
    return {
        "status": "passed", "counts": counts,
        "scope": "input validation and exact audit agreement on available recorded actions; no rerun of inference or LNS",
        "legacy_sha256": {
            p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest()
            for p in ("experiments/reject_ablation_20261029/route_audit.py", "experiments/shenzhen_real_road_20261112/road_audit.py")
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run()
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2)
    print(json.dumps(result, indent=2))
