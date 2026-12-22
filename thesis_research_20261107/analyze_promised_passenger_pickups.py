"""Pickup delay relative to the first announcement for each policy's served passengers."""
from pathlib import Path
import json

import numpy as np
import torch

HERE = Path(__file__).resolve().parent


def analyze(folder):
    data = torch.load(folder / "cases.pt", weights_only=True)["data"]
    rows = []
    with (folder / "rows.jsonl").open() as stream:
        for line in stream:
            r = json.loads(line)
            case = data[r["instance"]]
            promises = {}
            for event in r["commitment_trace"]:
                if event["event"] == "promise_created":
                    for order, promise in event["promises"].items():
                        assert int(order) not in promises
                        promises[int(order)] = promise["pickup_start"]
            pickup = {e["node"]:e["start"] for e in r["log"]
                      if e["event"] == "service" and e["node"] <= 50}
            assert set(pickup) == set(promises)
            delays = np.array([max(0, actual-promises[o]) for o,actual in pickup.items()
                               if int(case["node_type"][o-1]) == 1])
            assert len(delays) == r["passenger_completed"]
            dynamic = [o for o in pickup if r["releases"][str(o)] > 0]
            pax = sum(int(case["node_type"][o-1]) == 1 for o in dynamic)
            rows.append(dict(scene=r["instance"],rep=r["traffic_replication"],n=len(delays),
                median=float(np.median(delays)), p90=float(np.quantile(delays,.9)),
                above10=float(np.mean(delays>10+.006)), dynamic_pax=pax,
                dynamic_cargo=len(dynamic)-pax))
    assert len({(r["scene"],r["rep"]) for r in rows}) == len(rows) == 480
    assert all(sum(r["scene"]==s for r in rows)==30 for s in range(16))
    return dict(observations=sum(r["n"] for r in rows),
                **{k:float(np.mean([r[k] for r in rows])) for k in
                   ("median","p90","above10","dynamic_pax","dynamic_cargo")})


if __name__ == "__main__":
    out = {arm:analyze(HERE / f"dynamic_stochastic_confirmation_{arm}_h_v1")
           for arm in ("d1","d2","b10")}
    (HERE / "dynamic_promised_passenger_pickups_20261204.json").write_text(json.dumps(out,indent=2))
    print(out)
