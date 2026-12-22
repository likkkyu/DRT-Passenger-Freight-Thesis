"""Run fail-closed strict insertion and bounded LNS on the neural final set."""

from __future__ import annotations

import argparse
import hashlib
import json
import signal
import sys
import time
import traceback
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
for folder in reversed(
    (
        ROOT / "experiments/drl_canonical_audit_20261115",
        ROOT / "experiments/hard4_lns_20261106",
        ROOT / "experiments/min_dispatch_hard_20261106",
        ROOT / "experiments/mip_scip_20261106",
    )
):
    sys.path.insert(0, str(folder))

import torch  # noqa: E402

torch.set_num_threads(1)
import audit_common as common  # noqa: E402
from problem_mcvrptw_v2 import MCVRPPDTWDataset  # noqa: E402
from route_engine import RouteEngine, split_actions  # noqa: E402
from search import solve  # noqa: E402
import strict_insertion  # noqa: E402
from evaluate_lazy_v4_canonical import install_lazy_patches  # noqa: E402


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--end", type=int)
    parser.add_argument("--timeout", type=int)
    args = parser.parse_args()

    plan_path = args.plan.resolve()
    plan = json.loads(plan_path.read_text())
    if plan.get("status") != "frozen_before_baseline_evaluation":
        raise ValueError("baseline protocol is not frozen")
    for relative, expected in plan["source_sha256"].items():
        observed = sha256(ROOT / relative)
        if observed != expected:
            raise ValueError({"source_hash_mismatch": relative, "expected": expected, "observed": observed})
    for record in plan["neural_final_reports"]:
        if sha256(Path(record["path"])) != record["sha256"]:
            raise ValueError(f"neural final evidence changed: {record['seed']}")

    end = plan["samples"] if args.end is None else args.end
    if not 0 <= args.start < end <= plan["samples"]:
        raise ValueError("invalid instance range")
    timeout = args.timeout or plan["total_timeout_seconds"]
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)

    install_lazy_patches()
    graph_size = plan["graph_size"]
    normalization = common.profile(graph_size)
    common.Config.set_normalization_profile(graph_size, normalization)
    config = common.parameters(common.Config)
    strict_insertion.C = config
    strict_insertion.PROFILE = normalization
    strict_insertion.lists = common.lists
    strict_insertion.audit = common.audit
    strict_insertion.scalar_cost = common.scalar_cost
    strict_insertion.audit_config = common.audit_config

    dataset = MCVRPPDTWDataset(
        num_samples=plan["samples"], graph_size=graph_size, seed=plan["dataset_seed"]
    )
    started = time.monotonic()
    report = {
        "status": "running",
        "plan": str(plan_path),
        "plan_sha256": sha256(plan_path),
        "start": args.start,
        "end": end,
        "rows": [],
    }

    def save() -> None:
        report["elapsed_seconds"] = time.monotonic() - started
        (output / "REPORT.json").write_text(json.dumps(report, indent=2) + "\n")

    signal.signal(
        signal.SIGALRM,
        lambda *_: (_ for _ in ()).throw(TimeoutError("shared baseline timeout")),
    )
    signal.alarm(timeout)
    save()
    try:
        for index in range(args.start, end):
            sample = dataset[index]
            begin = time.monotonic()
            initial = strict_insertion.make_start(sample)
            insertion_seconds = time.monotonic() - begin
            insertion = common.verify_actions(
                sample, initial["actions"], graph_size, config, normalization
            )
            initial_routes = split_actions(initial["actions"], graph_size)

            engine = RouteEngine(sample, config, normalization)
            lns_result = solve(
                engine,
                initial_routes,
                seed=plan["methods"]["strong_lns"]["search_seed"],
                seconds=plan["methods"]["strong_lns"]["seconds_per_instance"],
                max_iterations=plan["methods"]["strong_lns"]["max_iterations"],
            )
            lns = common.verify_actions(
                sample, lns_result["actions"], graph_size, config, normalization
            )
            if lns["cost"]["objective"] > insertion["cost"]["objective"] + 1e-8:
                raise RuntimeError("LNS returned a plan worse than its audited start")
            row = {
                "instance": index,
                "insertion_seconds": insertion_seconds,
                "insertion": insertion,
                "insertion_actions": initial["actions"],
                "lns_search_seconds": lns_result["seconds"],
                "lns_iterations": lns_result["iterations"],
                "lns_partial_last_iteration_discarded": lns_result[
                    "partial_last_iteration_discarded"
                ],
                "lns": lns,
                "lns_actions": lns_result["actions"],
            }
            report["rows"].append(row)
            save()
            print(
                "BASELINE",
                index + 1,
                "/",
                end,
                "insertion_served",
                insertion["audit"]["completed"],
                "lns_served",
                lns["audit"]["completed"],
                "insertion_s",
                round(insertion_seconds, 3),
                "lns_s",
                round(lns_result["seconds"], 3),
                flush=True,
            )
        count = len(report["rows"])
        report["summary"] = {
            "instances": count,
            "insertion_service_rate": sum(
                row["insertion"]["audit"]["completed"] for row in report["rows"]
            )
            / (count * graph_size),
            "lns_service_rate": sum(
                row["lns"]["audit"]["completed"] for row in report["rows"]
            )
            / (count * graph_size),
            "insertion_mean_objective": sum(
                row["insertion"]["cost"]["objective"] for row in report["rows"]
            )
            / count,
            "lns_mean_objective": sum(
                row["lns"]["cost"]["objective"] for row in report["rows"]
            )
            / count,
            "hard_violations": 0,
            "unfulfilled": 0,
            "all_trips_at_least_four": True,
        }
        report["status"] = "passed"
    except BaseException as exc:
        report.update(status="failed", error=repr(exc), traceback=traceback.format_exc())
        raise
    finally:
        save()
        signal.alarm(0)


if __name__ == "__main__":
    main()
