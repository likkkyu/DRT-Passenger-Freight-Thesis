"""Replay archived actions and verify pairing, case uniqueness and aggregate fields."""
import hashlib
import json
from pathlib import Path
import sys

import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"audit_v2_20261126"))
from run_equal_budget import setup, sha, audit, audit_config, RouteEngine, split_actions


def fingerprint(sample):
    h = hashlib.sha256()
    for key in ("loc","time_windows","node_type","depot"):
        h.update(sample[key].contiguous().numpy().tobytes())
    return h.digest()


def main():
    old, config, profile, specs, _, _, warm = setup(50)
    base = HERE/"formal"
    protocol = json.loads((base/"protocol.json").read_text())
    assert protocol["source"] == sha(HERE/"run.py")
    cases = torch.load(base/"cases.pt", weights_only=False)
    keys = {fingerprint(s) for s in cases}
    assert len(keys) == len(cases) == protocol["cases"]
    assert not keys.intersection(fingerprint(s) for s in [*old,warm])
    labels = {f"{f}_{s}" for f in ("trained","random") for s,_,_ in specs}
    labels.add(f"nearest_{specs[0][0]}")
    verified = 0
    for i, sample in enumerate(cases):
        rows = json.loads((base/f"scene_{i:03}.json").read_text())
        assert set(rows) == labels
        engine = RouteEngine(sample,config,profile)
        for row in rows.values():
            for stage in ("initial","final"):
                r = row[stage]
                seq = r["actions"]
                status = audit(sample,seq,audit_config(config,50))
                assert not status["violations"] and not status["unfulfilled"]
                assert status["completed"] == r["completed"]
                assert abs(engine.cost(split_actions(seq,50))["objective"]-r["objective"]) < 1e-7
                passenger_ids = {j-50 for j in seq if 51<=j<=100 and sample["node_type"][j-51]==1}
                assert len(passenger_ids) == r["passengers"]
                verified += 1
    print(f"{len(cases)} distinct cases, no overlap with prior N50 confirmation or warm-up; {verified} plans verified")


if __name__ == "__main__":
    main()
