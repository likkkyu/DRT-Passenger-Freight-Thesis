"""Same single-thread CPU wall-clock deadline, including fresh construction."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import signal
import sys
import time

import torch

from cached_insertion import RouteEngine, make_start
from check_cached_insertion import audit_config
from validated_audit import ROOT, audit
from route_engine import split_actions
from search import solve


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def setup(n):
    if n == 50:
        sys.path.insert(0, str(ROOT/"experiments/neural_confirmation_20261107"))
        import evaluate_neural as ev
        from clock_patch import install as clock
        from timing_candidate import install as timing
        from completion_guard import install as guard
        from admission_targeted import install as admission
        from physical_guard_fast import install as fast, clear
        from run_v3 import install_policy
        from depot_noop import install as noop
        clock(); timing(); guard(); admission(); fast(); install_policy("learned"); noop()
        base = ROOT/"experiments/neural_confirmation_20261107/confirmation_v1"
        plan = read(base/"plan.json")
        config, profile = plan["physical_config"], plan["normalization_profile"]
        ev.Config.set_normalization_profile(n, profile)
        data = torch.load(base/"common_n50_seed20711369.pt", map_location="cpu", weights_only=False)["data"]
        specs = [m for m in plan["models"] if m["policy"] == "learned"]
        models = [(m["seed"], Path(m["checkpoint"]), m["sha256"]) for m in specs]
        warm = torch.load(ROOT/"experiments/paper_delivery_20261104/development_n50_seed614729.pt",
                          map_location="cpu", weights_only=False)["data"][0]
        kwargs = ev.KW
    else:
        sys.path.insert(0, str(ROOT/"experiments/drl_canonical_audit_20261115"))
        import audit_common as common
        from evaluate_lazy_v4_canonical import install_lazy_patches
        from admission_lazy_v4 import clear
        from run_v3 import install_policy
        from problem_mcvrptw_v2 import MCVRPPDTWDataset
        install_lazy_patches()
        install_policy("learned")
        profile = common.profile(n)
        common.Config.set_normalization_profile(n, profile)
        config = common.parameters(common.Config)
        data = MCVRPPDTWDataset(num_samples=100, graph_size=n, seed=2026111901)
        source = ROOT/"experiments/drl_canonical_audit_20261115/remote_evidence/lazy_transfer_formal_20261116/drl_lazy_v4_transfer_formal_20261116"
        hashes = read(ROOT/"experiments/lazy_v4_same_machine_timing_20261116/PROTOCOL.json")["checkpoint_sha256"]
        models = [(seed, source/f"seed_{seed}/outputs/pomo_n100_optimized/model_best.pt", hashes[str(seed)])
                  for seed in (314159, 271828, 161803)]
        warm = MCVRPPDTWDataset(num_samples=1, graph_size=n, seed=2026112601)[0]
        kwargs = dict(max_concurrent_open_orders=6, min_orders_per_dispatch=4,
                      enable_delivery_viability=True, enable_viability_fallback=False,
                      relax_pickup_commitment_trip_time=False)
    return data, config, profile, models, clear, kwargs, warm


def main(args):
    torch.set_num_threads(1)
    data, config, profile, specs, clear, kwargs, warm = setup(args.size)
    from evaluate_model import build_model_from_checkpoint
    from torch.utils.data import default_collate
    from completion_guard import STATS
    models = {}
    for seed, checkpoint, digest in specs:
        assert sha(checkpoint) == digest
        ckpt = torch.load(checkpoint, map_location="cpu", weights_only=False)
        assert ckpt["normalization_profile"] == profile
        model = build_model_from_checkpoint(ckpt, torch.device("cpu"))
        model.load_state_dict(ckpt["model_state_dict"])
        model.eval()
        model.set_decode_type("greedy")
        models[str(seed)] = model

    def neural_start(model, sample):
        clear()
        for key in STATS:
            STATS[key] = 0
        with torch.no_grad():
            j, ll, pi = model(default_collate([sample]), return_pi=True, state_kwargs=kwargs)
        assert torch.isfinite(j).all() and torch.isfinite(ll).all() and not STATS["failed_recoveries"]
        return pi[0].tolist()

    # Warm-up runs are never included in evaluated instances.
    for model in models.values():
        neural_start(model, warm)
    make_start(RouteEngine(warm, config, profile))
    indices = list(range(len(data))) if args.size == 50 else sorted(random.Random(20261126).sample(range(100), 30))
    if args.limit:
        indices = indices[:args.limit]
    budget = args.budget
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    source_paths = {Path(__file__).resolve(), ROOT/"experiments/audit_v2_20261126/cached_insertion.py",
                    ROOT/"experiments/audit_v2_20261126/validated_audit.py",
                    ROOT/"experiments/hard4_lns_20261106/search.py", ROOT/"experiments/hard4_lns_20261106/route_engine.py"}
    for name in ("problem_mcvrptw_v2", "state_mcvrptw_v2", "nets.attention_model",
                 "completion_guard", "clock_patch", "timing_candidate", "depot_noop",
                 "physical_guard_fast", "admission_targeted", "admission_lazy_v4", "lazy_decoder_v4"):
        if name in sys.modules and getattr(sys.modules[name], "__file__", None):
            source_paths.add(Path(sys.modules[name].__file__).resolve())
    plan = dict(scope="post-hoc same-CPU equal deadline comparison on frozen prior tests",
                pilot=bool(args.limit), size=args.size, deadline_seconds=budget, indices=indices,
                model_sha256={str(seed): digest for seed, _, digest in specs},
                source_sha256={str(p.relative_to(ROOT)): sha(p) for p in sorted(source_paths)},
                search_seed=1234, max_iterations=1000,
                policy="fresh construction plus search plus action materialization; audit and model load outside deadline; late candidate discarded, timely initial retained; no timely plan recorded as unavailable")
    (out/"protocol.json").write_text(json.dumps(plan, indent=2))
    deadline_cfg = audit_config(config, args.size)
    count = 0
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("equal deadline total timeout")))
    signal.alarm(args.timeout)
    try:
        for i in indices:
            sample = data[i]
            labels = ["insertion", *models]
            random.Random(20261126+i).shuffle(labels)
            row = dict(instance=i, methods={})
            for label in labels:
                begin = time.monotonic()
                if label == "insertion":
                    initial_engine = RouteEngine(sample, config, profile)
                    raw = initial_engine.actions(make_start(initial_engine))
                else:
                    raw = neural_start(models[label], sample)
                raw_elapsed = time.monotonic()-begin
                raw_audit = audit(sample, raw, deadline_cfg)
                assert not raw_audit["violations"] and not raw_audit["unfulfilled"]
                # Audit is not charged; total algorithmic time uses actual elapsed time
                # excluding this explicit evaluation-only replay.
                audit_elapsed = time.monotonic()-begin-raw_elapsed
                begin += audit_elapsed
                chosen = raw if raw_elapsed <= budget else None
                chosen_seconds = raw_elapsed if chosen is not None else None
                remaining = budget-(time.monotonic()-begin)
                record = dict(raw_actions=raw, raw_seconds=raw_elapsed, raw_audit=raw_audit,
                              search_attempted=False, search_timely=False, iterations=0)
                if chosen is not None and remaining > .02:
                    engine = RouteEngine(sample, config, profile)
                    remaining = budget-(time.monotonic()-begin)
                    if remaining > .02:
                        result = solve(engine, split_actions(raw, args.size), 1234, remaining-.015, 1000)
                        elapsed = time.monotonic()-begin
                        record.update(search_attempted=True, search_timely=elapsed <= budget,
                                      attempted_seconds=elapsed, iterations=result["iterations"])
                        if elapsed <= budget:
                            chosen = result["actions"]
                            chosen_seconds = elapsed
                if chosen is not None:
                    checked = audit(sample, chosen, deadline_cfg)
                    engine = RouteEngine(sample, config, profile)
                    cost = engine.cost(split_actions(chosen, args.size))
                    assert not checked["violations"] and not checked["unfulfilled"] and cost is not None
                    record.update(actions=chosen, audit=checked, cost=cost, timely=True, chosen_seconds=chosen_seconds)
                else:
                    record["timely"] = False
                row["methods"][label] = record
            (out/f"instance_{i:03d}.json").write_text(json.dumps(row, indent=2, allow_nan=False))
            count += 1
            print(f"N{args.size} {count}/{len(indices)} deadline={budget}s", flush=True)
    except BaseException as error:
        (out/"status.json").write_text(json.dumps(dict(status="failed", cases=count, error=repr(error))))
        raise
    else:
        (out/"status.json").write_text(json.dumps(dict(status="completed", cases=count)))
    finally:
        signal.alarm(0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--size", type=int, choices=(50, 100), required=True)
    parser.add_argument("--budget", type=float, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--timeout", type=int, default=7200)
    args = parser.parse_args()
    assert args.budget > 0 and args.timeout > 0
    main(args)
