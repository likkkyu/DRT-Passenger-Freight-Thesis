"""Run the static N50 sensitivity grid in a source-verified isolated copy."""
import argparse
import concurrent.futures
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
RATIOS = (30, 40, 50, 60, 70, 80, 90)
CAPS = (6, 7, 8, 9, 10, 11, 12)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2, allow_nan=False))
    tmp.replace(path)


def stage(out):
    plan = json.loads((HERE / "window_v1/tw05_plan.json").read_text())
    stage_root = out / "frozen"
    archived = ROOT / "research_releases/wtc2027_evidence_20261116/snapshot/frozen_code"
    for name, digest in plan["source_sha256"].items():
        source = ROOT / name
        if not source.exists() or sha(source) != digest:
            source = archived / name
        if not source.exists() or sha(source) != digest:
            raise ValueError(f"Missing frozen source: {name}")
        target = stage_root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    profile = Path("experiments/evaluation_alignment_20261103/snapshot/outputs/normalization_profiles/normalization_n50.json")
    (stage_root / profile).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / profile, stage_root / profile)
    plan["source_sha256"][str(profile)] = sha(stage_root / profile)
    for model in plan["models"]:
        if sha(Path(model["checkpoint"])) != model["sha256"]:
            raise ValueError("Checkpoint hash mismatch")
    insertion = stage_root / "experiments/min_dispatch_hard_20261106/strict_insertion.py"
    original = insertion.read_text()
    assert original.count("def make_start(sample):") == original.count("k=(n+5)//6") == 1
    insertion.write_text(original.replace("from bootstrap import *", "from scip_selective import lists, audit_config, scalar_cost\nfrom route_audit import audit").replace(
        "def make_start(sample):", "def make_start(sample, cap, C, PROFILE):").replace(
        "k=(n+5)//6", "k=(n+5)//6 if cap is None else cap"))
    plan["source_sha256"][str(insertion.relative_to(stage_root))] = sha(insertion)
    runner = stage_root / HERE.relative_to(ROOT) / Path(__file__).name
    shutil.copy2(__file__, runner)
    plan["source_sha256"][str(runner.relative_to(stage_root))] = sha(runner)
    return plan, runner


def worker(out, ratio, cap):
    plan = json.loads((out / "protocol.json").read_text())
    for name, digest in plan["source_sha256"].items():
        assert sha(ROOT / name) == digest, name
    sys.path.insert(0, str(HERE))
    import evaluate_learned as ev
    from clock_patch import install as clock
    from timing_candidate import install as timing
    from completion_guard import install as guard, STATS
    from admission_targeted import install as admission
    from physical_guard_fast import install as fast, clear
    from run_v3 import install_policy
    from depot_noop import install as noop
    from evaluate_model import build_model_from_checkpoint
    from route_audit import audit
    from torch.utils.data import default_collate
    from scenarios import make
    sys.path.insert(0, str(ROOT / "experiments/mip_scip_20261106"))
    from scip_selective import parameters, audit_config
    sys.path.insert(0, str(ROOT / "experiments/min_dispatch_hard_20261106"))
    from strict_insertion import make_start

    torch, config = ev.torch, ev.Config
    torch.set_num_threads(1)
    # Use the interior of the ceil bin so every decoder cap calculation is exact.
    config.DEFAULT_NUM_VEHICLE_RATIO = 1 / 6 if cap == 9 else (cap - .5) / 50
    assert math.ceil(50 * config.DEFAULT_NUM_VEHICLE_RATIO) == cap
    clock()
    timing()
    guard()
    admission()
    fast()
    install_policy("learned")
    noop()
    profile = json.loads((ev.SNAP / "outputs/normalization_profiles/normalization_n50.json").read_text())
    config.set_normalization_profile(50, profile)
    physical = parameters(config)
    cfg = audit_config(physical, 50, cap)
    assert cfg["vehicles"] == cap and cfg["min_dispatch"] == 4
    case_dir = out / f"p{ratio}_k{cap}"
    case_dir.mkdir()
    data = [make(n=50, samples=1, seed=seed, ratio=ratio/100)["data"][0] for seed in plan["instance_seeds"]]
    signature = []
    for sample in data:
        signature.append({name: hashlib.sha256(t.detach().contiguous().numpy().tobytes()).hexdigest()
                          for name, t in sample.items() if hasattr(t, "detach")})
    torch.save(data, case_dir / "scenarios.pt")
    write(case_dir / "input_signatures.json", signature)
    models = {}
    for spec in plan["models"]:
        checkpoint = Path(spec["checkpoint"])
        assert sha(checkpoint) == spec["sha256"]
        ckpt = torch.load(checkpoint, map_location="cpu", weights_only=False)
        assert ckpt["normalization_profile"] == profile and ckpt["args"]["cost_semantics_version"] == 4
        model = build_model_from_checkpoint(ckpt, torch.device("cpu"))
        model.load_state_dict(ckpt["model_state_dict"])
        model.eval()
        model.set_decode_type("greedy")
        models[spec["seed"]] = model

    completed = []
    for i, sample in enumerate(data):
        types = sample["node_type"][:50].tolist()
        pax = sum(t == 1 for t in types)
        batch = default_collate([sample])

        def checked(actions):
            inspected = audit(sample, actions, cfg)
            assert not inspected["violations"] and not inspected["unfulfilled"], inspected
            routes = ev.split_actions(actions, 50)
            engine = ev.RouteEngine(sample, physical, profile, vehicles=cap)
            cost = engine.cost(routes)
            assert cost is not None and len(routes) == inspected["vehicles"] <= cap and all(len(r) >= 8 for r in routes)
            ids = {node - 51 for node in actions if 51 <= node <= 100}
            assert len(ids) == inspected["completed"] == cost["completed"]
            ps = sum(types[j] == 1 for j in ids)
            with torch.no_grad():
                obj, details = ev.MCVRPPDTW.get_costs(batch, torch.tensor([actions], dtype=torch.long), return_details=True)
            assert abs(float(obj[0]) - cost["objective"]) < .02
            assert abs(float(details["total_cost_raw"][0]) - cost["raw_cost"]) < .02
            return dict(actions=actions, audit=inspected, trip_completed=[len(r)//2 for r in routes],
                        cost=cost, passenger_completed=ps, cargo_completed=len(ids)-ps)

        def pipeline(initial, start):
            engine = ev.RouteEngine(sample, physical, profile, vehicles=cap)
            result = ev.solve(engine, ev.split_actions(initial, 50), 1234, .5, 1000)
            elapsed = time.monotonic() - start
            before, after = checked(initial), checked(result["actions"])
            assert after["cost"]["objective"] <= before["cost"]["objective"] + 1e-8
            return dict(raw=before, hybrid=after, seconds=elapsed, lns_iterations=result["iterations"])

        row = dict(seed=plan["instance_seeds"][i], passenger_total=pax, cargo_total=50-pax, neural={})
        for seed, model in models.items():
            start = time.monotonic()
            clear()
            STATS["recoveries"] = STATS["failed_recoveries"] = 0
            with torch.no_grad():
                score, ll, pi = model(batch, return_pi=True, state_kwargs=ev.KW)
            assert torch.isfinite(score).all() and torch.isfinite(ll).all() and not STATS["failed_recoveries"]
            row["neural"][seed] = pipeline(pi[0].tolist(), start)
        start = time.monotonic()
        row["insertion"] = pipeline(make_start(sample, cap, physical, profile)["actions"], start)
        completed.append(row)
        write(case_dir / "results.json", completed)
        print(f"p{ratio} k{cap}  {i+1}/{len(data)}  hard4 and cap audit passed", flush=True)


def launch(out, pilot, jobs):
    out.mkdir(parents=True, exist_ok=False)
    plan, runner = stage(out)
    cells = [(p, 9) for p in RATIOS] + [(60, k) for k in CAPS if k != 9]
    if pilot:
        cells = [(30, 9), (90, 9), (60, 6), (60, 9), (60, 12)]
    write(out / "protocol.json", dict(
        pilot=pilot, cells=cells, instance_seeds=[990101] if pilot else list(range(23855120, 23855152)),
        source_sha256=plan["source_sha256"], models=plan["models"], jobs=jobs,
        orders=50, hard_minimum_per_trip=4, lns_seconds=.5, search_seed=1234,
        baseline=[60, 9], cap_units="maximum independent depot-to-depot dispatches",
        ratio_design="Bernoulli passenger-type probability; common independently initialized instance seeds",
        lns_replication="single wall-clock-budget run per start, with matched worker count and fixed RNG seed"))
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", KMP_USE_SHM="0",
               KMP_DUPLICATE_LIB_OK="TRUE")

    def run(cell):
        ratio, cap = cell
        with (out / f"p{ratio}_k{cap}.log").open("x") as log:
            subprocess.run([sys.executable, "-B", str(runner), str(out), "--worker", str(ratio), str(cap)],
                           cwd=runner.parents[2], env=env, stdout=log, stderr=subprocess.STDOUT,
                           timeout=120 if pilot else 1800, check=True)
        print(f"Completed p{ratio} k{cap}", flush=True)

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            list(pool.map(run, cells))
        write(out / "status.json", {"status": "completed", "cells": len(cells)})
    except BaseException as error:
        write(out / "status.json", {"status": "failed", "error": repr(error)})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--jobs", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--worker", nargs=2, type=int)
    args = parser.parse_args()
    if args.worker:
        worker(args.output.resolve(), *args.worker)
    else:
        launch(args.output.resolve(), args.pilot, args.jobs)
