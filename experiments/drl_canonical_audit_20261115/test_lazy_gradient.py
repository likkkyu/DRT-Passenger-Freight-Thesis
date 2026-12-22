"""CPU gradient/optimizer gate for the lazy certificate proposal policy."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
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
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--samples", type=int, default=4)
    parser.add_argument("--seed", type=int, default=20261115)
    parser.add_argument("--timeout", type=int, default=600)
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists():
        parser.error("Refusing to overwrite output")
    signal.signal(
        signal.SIGALRM,
        lambda *_: (_ for _ in ()).throw(TimeoutError("gradient test timeout")),
    )
    signal.alarm(args.timeout)
    torch.set_num_threads(1)
    torch.manual_seed(args.seed)

    from clock_patch import install as install_clock
    from timing_candidate import install as install_timing
    from completion_guard import install as install_completion
    from admission_lazy_v4 import STATS, clear, install as install_admission
    from lazy_decoder_v4 import install as install_decoder
    from run_v3 import install_policy
    from depot_noop import install as install_noop

    install_clock()
    install_timing()
    install_completion()
    install_admission()
    install_policy("learned")
    install_noop()
    install_decoder()

    from evaluate_model import build_model_from_checkpoint
    from problem_mcvrptw_v2 import Config
    from route_audit import audit

    scenario_path = Path(args.scenario).resolve()
    scenario = torch.load(scenario_path, map_location="cpu", weights_only=False)
    data = scenario["data"][: args.samples]
    graph_size = int(scenario["meta"]["graph_size"])
    checkpoint_path = Path(args.checkpoint).resolve()
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    profile = json.loads(
        (
            SNAP
            / f"outputs/normalization_profiles/normalization_n{graph_size}.json"
        ).read_text(encoding="utf-8")
    )
    Config.set_normalization_profile(graph_size, profile)
    if "excess_minutes" in scenario["meta"]:
        Config.PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES = scenario["meta"]["excess_minutes"]
    model = build_model_from_checkpoint(checkpoint, torch.device("cpu"))
    model.load_state_dict(checkpoint["model_state_dict"])
    model.train()
    model.set_decode_type("sampling")
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-6)
    batch = default_collate(data)
    clear()
    state_kwargs = {
        "max_concurrent_open_orders": 6,
        "min_orders_per_dispatch": 4,
        "enable_delivery_viability": True,
        "enable_viability_fallback": False,
        "relax_pickup_commitment_trip_time": False,
    }
    started = time.perf_counter()
    objective, log_likelihood, pi = model(
        batch, return_pi=True, state_kwargs=state_kwargs
    )
    advantage = objective.detach() - objective.detach().mean()
    loss = (advantage * log_likelihood).mean()
    if not torch.isfinite(objective).all() or not torch.isfinite(log_likelihood).all():
        raise AssertionError("non-finite forward output")
    if not torch.isfinite(loss):
        raise AssertionError("non-finite proposal-sequence loss")
    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    gradient_tensors = [
        parameter.grad
        for parameter in model.parameters()
        if parameter.grad is not None
    ]
    finite_gradients = all(torch.isfinite(grad).all().item() for grad in gradient_tensors)
    nonzero_gradient_tensors = sum(
        int(torch.count_nonzero(grad).item() > 0) for grad in gradient_tensors
    )
    if not gradient_tensors or not finite_gradients or nonzero_gradient_tensors == 0:
        raise AssertionError("missing, non-finite, or zero gradients")
    named_parameters = dict(model.named_parameters())
    probe_name = next(
        name
        for name, parameter in named_parameters.items()
        if parameter.grad is not None and torch.count_nonzero(parameter.grad).item() > 0
    )
    before = named_parameters[probe_name].detach().clone()
    optimizer.step()
    max_parameter_change = float(
        (named_parameters[probe_name].detach() - before).abs().max()
    )
    if not math.isfinite(max_parameter_change) or max_parameter_change <= 0:
        raise AssertionError("optimizer did not change the probed parameter")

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
    audits = [audit(sample, pi[i].tolist(), audit_config) for i, sample in enumerate(data)]
    if any(row["violations"] or row["unfulfilled"] for row in audits):
        raise AssertionError(audits)
    report = {
        "status": "passed",
        "scope": "CPU sampling-gradient gate; not model-quality evidence",
        "samples": len(data),
        "seed": args.seed,
        "seconds": time.perf_counter() - started,
        "objective": objective.detach().tolist(),
        "log_likelihood": log_likelihood.detach().tolist(),
        "loss": float(loss.detach()),
        "gradient_tensors": len(gradient_tensors),
        "nonzero_gradient_tensors": nonzero_gradient_tensors,
        "finite_gradients": finite_gradients,
        "probed_parameter": probe_name,
        "max_parameter_change": max_parameter_change,
        "hard_invalid": 0,
        "unfulfilled": 0,
        "admission_stats": dict(STATS),
        "scenario_sha256": hashlib.sha256(scenario_path.read_bytes()).hexdigest(),
        "checkpoint_sha256": hashlib.sha256(checkpoint_path.read_bytes()).hexdigest(),
    }
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    signal.alarm(0)


if __name__ == "__main__":
    main()
