"""Run a service-separated counterfactual on the frozen Shenzhen test pool.

The script never changes the frozen collaborative results.  Each original N50
instance is split into passenger-only and cargo-only subproblems.  Both retain
the original road matrices and hard-four dispatch rule, and each receives its
own fixed LNS budget.  The output is therefore a conservative operational
counterfactual, not an observed Shenzhen fleet.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import signal
import sys
import time
from pathlib import Path

import torch


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ROAD_DIR = ROOT / "experiments" / "shenzhen_real_road_20261112"
LNS_DIR = ROOT / "experiments" / "hard4_lns_20261106"
sys.path.insert(0, str(ROAD_DIR))
sys.path.insert(0, str(LNS_DIR))

from greedy_hard4 import make_start
from road_audit import audit_routes
from road_route_engine import RoadRouteEngine
from search import solve


DEFAULT_POOL = ROAD_DIR / "road_native_formal_test_v1_seed2026111401_n128.pt"
DEFAULT_MANIFEST = ROAD_DIR / "road_native_formal_test_v1_seed2026111401_n128.json"
DEFAULT_MODEL_LOCK = ROAD_DIR / "road_native_model_lock_v1.json"
DEFAULT_PLAN = ROAD_DIR / "formal_p1_v1" / "plan.json"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def subset_sample(sample: dict, keep_orders: list[int]) -> dict:
    """Reindex a sample to selected zero-based orders without changing data."""
    old_n = int(sample["n_orders"].item())
    keep = sorted(int(value) for value in keep_orders)
    if not keep or keep[0] < 0 or keep[-1] >= old_n or len(set(keep)) != len(keep):
        raise ValueError("Selected orders must be a nonempty unique subset")
    new_n = len(keep)
    terminal_indices = keep + [old_n + value for value in keep]
    matrix_indices = [0] + [value + 1 for value in terminal_indices]
    t_idx = torch.tensor(terminal_indices, dtype=torch.long)
    m_idx = torch.tensor(matrix_indices, dtype=torch.long)

    result = {
        "depot": sample["depot"].clone(),
        "loc": sample["loc"].index_select(0, t_idx).clone(),
        "node_type": sample["node_type"].index_select(0, t_idx).clone(),
        "demand_passenger": sample["demand_passenger"].index_select(0, t_idx).clone(),
        "demand_cargo": sample["demand_cargo"].index_select(0, t_idx).clone(),
        "time_windows": sample["time_windows"].index_select(0, t_idx).clone(),
        "pickup_delivery_pairs": torch.arange(new_n, dtype=torch.long),
        "n_orders": torch.tensor(new_n, dtype=sample["n_orders"].dtype),
        "road_node_ids": sample["road_node_ids"].index_select(0, m_idx).clone(),
        "road_lonlat": sample["road_lonlat"].index_select(0, m_idx).clone(),
        "road_distance_matrix_km": sample["road_distance_matrix_km"].index_select(0, m_idx).index_select(1, m_idx).clone(),
        "road_travel_time_matrix_hours": sample["road_travel_time_matrix_hours"].index_select(0, m_idx).index_select(1, m_idx).clone(),
    }
    # This mask is not used by the scalar baselines, but preserving a valid
    # remapped representation makes the artifact independently inspectable.
    size = 2 * new_n + 1
    mask = torch.zeros((size, size), dtype=torch.bool)
    for order in range(new_n):
        mask[order + 1, new_n + order + 1] = True
    result["pd_pair_mask"] = mask
    return result


def split_by_type(sample: dict) -> tuple[dict, dict, dict]:
    n = int(sample["n_orders"].item())
    pickup_types = sample["node_type"][:n].detach().cpu().tolist()
    passenger = [index for index, value in enumerate(pickup_types) if float(value) == 1.0]
    cargo = [index for index, value in enumerate(pickup_types) if float(value) == 0.0]
    if len(passenger) + len(cargo) != n:
        raise ValueError("Every order must be passenger or cargo")
    return subset_sample(sample, passenger), subset_sample(sample, cargo), {
        "passenger_orders": len(passenger),
        "cargo_orders": len(cargo),
    }


def evaluate_subproblem(sample: dict, config: dict, profile: dict, seconds: float, seed: int) -> dict:
    engine = RoadRouteEngine(sample, config, profile)
    start_time = time.monotonic()
    initial = make_start(engine)
    insertion_seconds = time.monotonic() - start_time
    initial_cost = engine.cost(initial)
    initial_audit = audit_routes(sample, initial, config)
    if initial_cost is None or not initial_audit["valid"]:
        raise AssertionError(("invalid insertion", initial_audit))

    search_start = time.monotonic()
    result = solve(engine, initial, seed=seed, seconds=seconds, max_iterations=1000)
    search_wall = time.monotonic() - search_start
    final_audit = audit_routes(sample, result["routes"], config)
    if not final_audit["valid"] or result["cost"]["objective"] > initial_cost["objective"] + 1e-8:
        raise AssertionError(("invalid LNS", final_audit))
    return {
        "orders": int(sample["n_orders"].item()),
        "vehicle_limit": math.ceil(int(sample["n_orders"].item()) / 6),
        "insertion": {
            "cost": initial_cost,
            "audit": initial_audit,
            "seconds": insertion_seconds,
        },
        "lns": {
            "cost": result["cost"],
            "audit": final_audit,
            "routes": [list(route) for route in result["routes"]],
            "search_seconds": result["seconds"],
            "search_wall_seconds": search_wall,
            "integrated_seconds": insertion_seconds + search_wall,
            "iterations": result["iterations"],
            "partial_last_iteration_discarded": result["partial_last_iteration_discarded"],
            "route_evaluations": result["route_evaluations"],
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--test-pool", type=Path, default=DEFAULT_POOL)
    parser.add_argument("--test-manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--model-lock", type=Path, default=DEFAULT_MODEL_LOCK)
    parser.add_argument("--plan", type=Path, default=DEFAULT_PLAN)
    parser.add_argument("--lns-seconds", type=float, default=3.0)
    parser.add_argument("--lns-seed", type=int, default=1234)
    parser.add_argument("--max-minutes", type=float, default=35.0)
    parser.add_argument("--limit", type=int, default=None, help="Preflight only; omit for the formal 128 cases")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(f"Refusing to overwrite {args.output}")
    if args.lns_seconds <= 0 or args.max_minutes <= 0:
        raise ValueError("Finite positive budgets are required")

    frozen = torch.load(args.test_pool, map_location="cpu", weights_only=True)
    manifest = json.loads(args.test_manifest.read_text())
    if frozen["meta"].get("purpose") != "formal_test":
        raise ValueError("The counterfactual requires the frozen formal test")
    if manifest.get("sha256") != digest(args.test_pool):
        raise ValueError("Frozen test hash differs from its manifest")
    if frozen["meta"].get("model_lock_sha256") != digest(args.model_lock):
        raise ValueError("Frozen test is not linked to the locked models")
    plan = json.loads(args.plan.read_text())
    config = dict(plan["physical_config"])
    profile = dict(plan["normalization_profile"])
    samples = frozen["data"][: args.limit]

    args.output.mkdir(parents=True)
    report = {
        "status": "running",
        "scope": "same-instance passenger-only plus cargo-only counterfactual on frozen Shenzhen road test",
        "interpretation": "scenario analysis, not observed fleet operation",
        "test_pool_sha256": digest(args.test_pool),
        "test_manifest_sha256": digest(args.test_manifest),
        "model_lock_sha256": digest(args.model_lock),
        "plan_sha256": digest(args.plan),
        "lns_seconds_per_subproblem": args.lns_seconds,
        "total_lns_seconds_per_separated_instance": 2 * args.lns_seconds,
        "lns_seed": args.lns_seed,
        "hard_four_applied_to_both_subproblems": True,
        "energy_model": {
            "matched_electric_counterfactual": True,
            "energy_base_kwh_per_km": config["ENERGY_BASE"],
            "weight_reference_kg": config["ENERGY_WEIGHT_REF"],
            "note": "Cargo-vehicle intensity sensitivity is postprocessed on fixed routes.",
        },
        "source_sha256": {
            str(Path(__file__).resolve().relative_to(ROOT)): digest(Path(__file__)),
            str((ROAD_DIR / "road_route_engine.py").relative_to(ROOT)): digest(ROAD_DIR / "road_route_engine.py"),
            str((ROAD_DIR / "road_audit.py").relative_to(ROOT)): digest(ROAD_DIR / "road_audit.py"),
            str((ROAD_DIR / "greedy_hard4.py").relative_to(ROOT)): digest(ROAD_DIR / "greedy_hard4.py"),
            str((LNS_DIR / "search.py").relative_to(ROOT)): digest(LNS_DIR / "search.py"),
        },
        "rows": [],
    }
    started = time.monotonic()
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("counterfactual timeout")))
    signal.alarm(max(1, int(args.max_minutes * 60)))
    try:
        for index, sample in enumerate(samples):
            passenger, cargo, counts = split_by_type(sample)
            passenger_result = evaluate_subproblem(passenger, config, profile, args.lns_seconds, args.lns_seed)
            cargo_result = evaluate_subproblem(cargo, config, profile, args.lns_seconds, args.lns_seed)
            row = {
                "test_index": index,
                **counts,
                "passenger_only": passenger_result,
                "cargo_only": cargo_result,
            }
            report["rows"].append(row)
            (args.output / f"instance_{index:03d}.json").write_text(json.dumps(row, ensure_ascii=False, indent=2) + "\n")
            report["elapsed_seconds"] = time.monotonic() - started
            (args.output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
            pc = passenger_result["lns"]["cost"]
            cc = cargo_result["lns"]["cost"]
            print(
                f"LOW_CARBON {index + 1}/{len(samples)} "
                f"served={pc['completed'] + cc['completed']}/{counts['passenger_orders'] + counts['cargo_orders']} "
                f"vkt={pc['distance'] + cc['distance']:.2f} "
                f"kwh={pc['energy'] + cc['energy']:.2f} "
                f"elapsed_s={report['elapsed_seconds']:.1f}",
                flush=True,
            )
        report["status"] = "completed"
    except BaseException as error:
        report.update(status="failed", error=repr(error))
        raise
    finally:
        signal.alarm(0)
        report["elapsed_seconds"] = time.monotonic() - started
        (args.output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"status": report["status"], "instances": len(report["rows"]), "elapsed_seconds": report["elapsed_seconds"]}, indent=2))


if __name__ == "__main__":
    main()

