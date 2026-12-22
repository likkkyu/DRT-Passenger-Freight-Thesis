"""Paired one-checkpoint CPU evaluation of complete and lazy hard-four masks."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import signal
import sys
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SNAP = ROOT / "experiments/evaluation_alignment_20261103/snapshot"
for folder in reversed(
    (
        HERE,
        ROOT / "experiments/dispatch_clock_fix_20261106",
        ROOT / "experiments/hard4_speed_20261106",
        SNAP / "experiments/reject_ablation_20261029",
        SNAP / "experiments/sensitivity_20261030",
        SNAP,
    )
):
    sys.path.insert(0, str(folder))

import torch  # noqa: E402
from torch.utils.data import default_collate  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode", choices=("complete_v3", "complete_v4", "lazy"), required=True
    )
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--samples", type=int, default=1)
    parser.add_argument("--output", required=True)
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--trace-step", type=int, default=-1)
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists():
        parser.error("Refusing to overwrite output")
    signal.signal(
        signal.SIGALRM,
        lambda *_: (_ for _ in ()).throw(TimeoutError("paired CPU evaluation timeout")),
    )
    signal.alarm(args.timeout)
    torch.set_num_threads(1)

    from clock_patch import install as install_clock
    from timing_candidate import install as install_timing
    from completion_guard import install as install_completion
    from run_v3 import install_policy
    from depot_noop import install as install_noop

    install_clock()
    install_timing()
    install_completion()
    if args.mode == "complete_v3":
        from admission_targeted import STATS, clear, install as install_admission
    elif args.mode == "complete_v4":
        from admission_lazy_v4 import STATS, clear, install as base_install

        install_admission = lambda: base_install(eager=True)
    else:
        from admission_lazy_v4 import STATS, clear, install as install_admission
    install_admission()
    install_policy("learned")
    install_noop()
    if args.mode == "lazy":
        from lazy_decoder_v4 import install as install_decoder

        install_decoder()

    from evaluate_model import build_model_from_checkpoint
    from problem_mcvrptw_v2 import Config, MCVRPPDTW
    from route_audit import audit

    scenario_path = Path(args.scenario).resolve()
    scenario = torch.load(scenario_path, map_location="cpu", weights_only=False)
    data = scenario["data"][: args.samples]
    graph_size = int(scenario["meta"]["graph_size"])
    checkpoint_path = Path(args.checkpoint).resolve()
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    profile_path = SNAP / f"outputs/normalization_profiles/normalization_n{graph_size}.json"
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    Config.set_normalization_profile(graph_size, profile)
    if "excess_minutes" in scenario["meta"]:
        Config.PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES = scenario["meta"]["excess_minutes"]
    model = build_model_from_checkpoint(checkpoint, torch.device("cpu"))
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()
    model.set_decode_type("greedy")
    trace = []
    if args.trace_step >= 0:
        original_get_log_p = model._get_log_p
        counter = {"step": 0}

        def traced_get_log_p(fixed, state, *call_args, **call_kwargs):
            result = original_get_log_p(fixed, state, *call_args, **call_kwargs)
            if counter["step"] == args.trace_step:
                log_p, mask, _ = result
                fields = {}
                for name in (
                    "prev_a",
                    "current_time",
                    "trip_start_time",
                    "used_capacity_passenger",
                    "used_capacity_cargo",
                    "visited_",
                    "picked_up_",
                    "rejected_",
                    "served_orders_since_dispatch",
                    "deadlock_count",
                    "terminal_",
                ):
                    tensor = getattr(state, name).detach().cpu().contiguous()
                    fields[name] = hashlib.sha256(tensor.numpy().tobytes()).hexdigest()
                top = torch.topk(log_p[0, 0], k=min(10, log_p.shape[-1]))
                trace.append(
                    {
                        "step": counter["step"],
                        "state_hashes": fields,
                        "top_nodes": top.indices.tolist(),
                        "top_log_p": top.values.tolist(),
                        "masked_nodes": mask[0, 0].nonzero().flatten().tolist(),
                    }
                )
            counter["step"] += 1
            return result

        model._get_log_p = traced_get_log_p
    clear()
    state_kwargs = {
        "max_concurrent_open_orders": 6,
        "min_orders_per_dispatch": 4,
        "enable_delivery_viability": True,
        "enable_viability_fallback": False,
        "relax_pickup_commitment_trip_time": False,
    }
    audit_config = {
        "start": Config.OPERATION_START,
        "end": Config.OPERATION_END,
        "area": Config.AREA_SIZE,
        "speed": Config.VEHICLE_SPEED,
        "trip": Config.MAX_TRIP_TIME,
        "service": Config.SERVICE_TIME,
        "min_dispatch": 4,
        "hard_cargo": Config.HARD_CARGO_PICKUP_TIMEWINDOW,
        "ride": Config.PASSENGER_MAX_RIDE_TIME_MINUTES / 60,
        "excess": Config.PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES / 60,
        "max_open": 6,
        "vehicles": int(checkpoint["normalization_profile"].get("num_vehicles", 9)),
    }
    rows = []
    started = time.perf_counter()
    for index, sample in enumerate(data):
        batch = default_collate([sample])
        with torch.no_grad():
            objective, log_likelihood, pi = model(
                batch, return_pi=True, state_kwargs=state_kwargs
            )
            common_objective, _ = MCVRPPDTW.get_costs(batch, pi, return_details=True)
        actions = pi[0].tolist()
        route = audit(sample, actions, audit_config)
        if route["violations"] or route["unfulfilled"]:
            raise AssertionError((index, route))
        if not torch.allclose(objective, common_objective, atol=0.02, rtol=0):
            raise AssertionError("model/common objective mismatch")
        rows.append(
            {
                "instance": index,
                "objective": float(objective[0]),
                "log_likelihood": float(log_likelihood[0]),
                "actions": actions,
                "audit": route,
            }
        )
    report = {
        "status": "passed",
        "scope": "paired engineering evaluation; not a publication result",
        "mode": args.mode,
        "samples": len(rows),
        "seconds": time.perf_counter() - started,
        "scenario_sha256": hashlib.sha256(scenario_path.read_bytes()).hexdigest(),
        "checkpoint_sha256": hashlib.sha256(checkpoint_path.read_bytes()).hexdigest(),
        "rows": rows,
        "admission_stats": dict(STATS),
        "trace": trace,
    }
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    signal.alarm(0)


if __name__ == "__main__":
    main()
