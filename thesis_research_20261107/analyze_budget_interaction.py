"""Post hoc paired interaction of search budget and single-plan resequencing."""
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE / "dynamic_equal_epoch_budget_20261127"


def analyze(dataset):
    differences = []
    for i in range(32):
        scene = json.loads((ARCHIVE / f"{dataset}_{i:03}.json").read_text())
        assert scene["dataset"] == dataset and scene["instance"] == i
        releases = scene["releases"]
        counts = {}
        for row in scene["results"]:
            if row["label"] not in ("D1-SP", "D2-SP"):
                continue
            key = row["label"], row["budget_seconds"]
            assert key not in counts and row["cap"] == 5 and row["minimum"] == 4
            delivered = [e["node"]-50 for e in row["log"] if e["event"] == "service" and e["node"] > 50]
            n = sum(releases[str(o)] > 0 for o in delivered)
            assert len(set(delivered)) == len(delivered) and n == row["dynamic_completed"]
            counts[key] = n
        assert len(counts) == 4
        gains = [counts["D2-SP", b] - counts["D1-SP", b] for b in (.05, .20)]
        differences.append(gains[1] - gains[0])
    values = np.array(differences)
    draws = np.random.default_rng(26120450).choice(values, (20000, len(values)))
    return dict(paired_changes=differences, mean=float(values.mean()),
                interval=np.quantile(draws.mean(axis=1), [.025,.975]).tolist(),
                increased=int(sum(values>0)), unchanged=int(sum(values==0)), decreased=int(sum(values<0)))


if __name__ == "__main__":
    result = {k:analyze(k) for k in ("synthetic","shenzhen_gps")}
    (HERE / "budget_interaction_20261204.json").write_text(json.dumps(result,indent=2)+"\n")
    print(result)
