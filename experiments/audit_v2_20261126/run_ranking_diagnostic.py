"""Matched N50 test of learned, random-initialized and index-ordered construction."""
import json
import random
import time
from pathlib import Path

import torch
from torch.utils.data import default_collate

from run_equal_budget import setup, sha, audit_config, audit, RouteEngine, split_actions, solve


def main():
    torch.set_num_threads(1)
    data, config, profile, specs, clear, kwargs, warm = setup(50)
    from evaluate_model import build_model_from_checkpoint
    import physical_guard_fast as guard
    from completion_guard import STATS

    output = Path(__file__).parent / "ranking_diagnostic_n50"
    output.mkdir(exist_ok=False)
    labels = {}
    for seed, path, digest in specs:
        assert sha(path) == digest
        checkpoint = torch.load(path, map_location="cpu", weights_only=False)
        for family in ("trained", "random", "index"):
            if family == "index" and any(k.startswith("index") for k in labels):
                continue
            torch.manual_seed(seed)
            model = build_model_from_checkpoint(checkpoint, torch.device("cpu"))
            if family == "trained":
                model.load_state_dict(checkpoint["model_state_dict"])
            if family == "index":
                model._select_node = lambda log_p, mask: (~mask).int().argmax(1)
            model.eval()
            model.set_decode_type("greedy")
            labels[f"{family}_{seed}"] = model

    def construct(model, sample):
        clear()
        for key in STATS:
            STATS[key] = 0
        with torch.no_grad():
            cost, ll, pi = model(default_collate([sample]), return_pi=True, state_kwargs=kwargs)
        assert torch.isfinite(cost).all() and torch.isfinite(ll).all() and not STATS["failed_recoveries"]
        return pi[0].tolist()

    plan = dict(n=len(data), seeds=[s for s, _, _ in specs], checkpoints=[h for _, _, h in specs],
                primary="paired trained minus random initial completed orders; average seeds within scene",
                secondary="index first legal action; common total 3 s construction plus LNS; cutoff at candidate return",
                bootstrap_seed=281129, draws=20000, source_sha256=sha(Path(__file__)),
                dataset="confirmation_v1/common_n50_seed20711369.pt", labels=list(labels))
    (output/"protocol.json").write_text(json.dumps(plan, indent=2))
    for model in labels.values():
        construct(model, warm)
    for i, sample in enumerate(data):
        rows = {}
        order = list(labels)
        random.Random(281129+i).shuffle(order)
        for label in order:
            start = time.perf_counter()
            actions = construct(labels[label], sample)
            elapsed = time.perf_counter()-start
            raw = audit(sample, actions, audit_config(config, 50))
            assert not raw["violations"] and not raw["unfulfilled"]
            chosen = actions if elapsed <= 3 else None
            search_start = time.perf_counter()
            engine = RouteEngine(sample, config, profile)
            remaining = 3-elapsed-(time.perf_counter()-search_start)
            if chosen is not None and remaining > .02:
                improved = solve(engine, split_actions(actions, 50), 1234, remaining-.015, 1000)
                if elapsed + time.perf_counter()-search_start <= 3:
                    chosen = improved["actions"]
            final = audit(sample, chosen, audit_config(config, 50)) if chosen is not None else None
            assert final is None or (not final["violations"] and not final["unfulfilled"])
            rows[label] = dict(actions=actions, final_actions=chosen, completed=raw["completed"],
                               final_completed=final["completed"] if final else 0, seconds=elapsed,
                               certificate_calls=guard.STATS["calls"], candidates=guard.STATS["candidates"])
        (output/f"scene_{i:03d}.json").write_text(json.dumps(rows, allow_nan=False))
        print(i+1, flush=True)


if __name__ == "__main__":
    main()
