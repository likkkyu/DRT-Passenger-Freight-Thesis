"""Fresh, paired N50 action-ranking experiment with a common frozen decoder."""
from pathlib import Path
import sys
import json
import random
import time

import torch
from torch.utils.data import default_collate

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "audit_v2_20261126"))
from run_equal_budget import setup, sha, audit_config, audit, RouteEngine, split_actions, solve


def nearest_policy(sample):
    coords = torch.cat([sample["depot"].reshape(1, 2), sample["loc"]])
    distances = torch.cdist(coords, coords)
    current = 0

    def select(scores, mask):
        nonlocal current
        valid = (~mask[0]).nonzero().flatten().tolist()
        service = [j for j in valid if 0 < j < len(coords)]
        chosen = min(service, key=lambda j: (float(distances[current, j]), j)) if service else min(valid)
        if chosen < len(coords):
            current = chosen
        return torch.tensor([chosen])
    return select


def main():
    _, config, profile, specs, clear, kwargs, warm = setup(50)
    from problem_mcvrptw_v2 import MCVRPPDTWDataset
    from evaluate_model import build_model_from_checkpoint
    from completion_guard import STATS

    out = HERE / "formal"
    out.mkdir(exist_ok=False)
    models = {}
    for seed, path, digest in specs:
        assert sha(path) == digest
        ck = torch.load(path, weights_only=False, map_location="cpu")
        for family in ["trained", "random"] + (["nearest"] if not models else []):
            torch.manual_seed(seed)
            m = build_model_from_checkpoint(ck, torch.device("cpu"))
            if family == "trained":
                m.load_state_dict(ck["model_state_dict"])
            m.eval()
            m.set_decode_type("greedy")
            models[f"{family}_{seed}"] = m
    plan = dict(cases=32, orders=50, dataset_seed=261202713, draws=100000, bootstrap_seed=261202714,
                primary="initial J; trained minus random and nearest; paired scene means; Bonferroni 97.5% marginal intervals",
                secondary="completed by type, raw cost, initial seconds, final J and service with additional 0.5s LNS",
                rule="nearest legal service, tie lower index; otherwise depot before reject",
                models={str(s):h for s,_,h in specs}, config=config, profile=profile, kwargs=kwargs,
                source=sha(Path(__file__)), lns_seed=1234)
    (out/"protocol.json").write_text(json.dumps(plan, indent=2))
    data = MCVRPPDTWDataset(num_samples=plan["cases"], graph_size=50, seed=plan["dataset_seed"])
    torch.save([data[i] for i in range(len(data))], out/"cases.pt")

    def construct(label, sample):
        model = models[label]
        clear()
        for k in STATS:
            STATS[k] = 0
        if label.startswith("nearest"):
            model._select_node = nearest_policy(sample)
        with torch.no_grad():
            cost, ll, pi = model(default_collate([sample]), return_pi=True, state_kwargs=kwargs)
        assert torch.isfinite(cost).all() and torch.isfinite(ll).all() and not STATS["failed_recoveries"]
        return pi[0].tolist()

    for label in models:
        construct(label, warm)
    for i, sample in enumerate(data):
        rows = {}
        order = list(models)
        random.Random(261202715+i).shuffle(order)
        for label in order:
            start = time.perf_counter()
            actions = construct(label, sample)
            seconds = time.perf_counter()-start
            engine = RouteEngine(sample, config, profile)
            routes = split_actions(actions, 50)
            final = solve(engine, routes, plan["lns_seed"], .5, 1000)["actions"]
            record = dict(seconds=seconds)
            for stage, seq in (("initial", actions), ("final", final)):
                check = audit(sample, seq, audit_config(config, 50))
                assert not check["violations"] and not check["unfulfilled"]
                metrics = engine.cost(split_actions(seq, 50))
                assert metrics["completed"] == check["completed"]
                passenger = sum(51 <= j <= 100 and sample["node_type"][j-51].item()==1 for j in seq)
                record[stage] = dict(actions=seq, passengers=passenger, **metrics)
            rows[label] = record
        (out/f"scene_{i:03}.json").write_text(json.dumps(rows, allow_nan=False))
        print(i+1, flush=True)


if __name__ == "__main__":
    main()
