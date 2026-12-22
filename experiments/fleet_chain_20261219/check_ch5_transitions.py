"""Recompute paired dynamic freight outcomes and count timed epochs.
Run from the project root using Python 3, PyTorch 2.6 and NumPy.
Identities are (scene, repeat, order); the bootstrap unit is the scene.
"""
import json
import hashlib
from pathlib import Path
import numpy as np
import torch

base = Path("thesis_research_20261107/dynamic_equal_epoch_budget_20261127")
def read(path):
    return json.loads(path.read_text())

assert hashlib.sha256((base/"cases.pt").read_bytes()).hexdigest() == read(base/"protocol.json")["paired_case_sha256"]
samples = torch.load(base/"cases.pt", weights_only=True, map_location="cpu")["data"]
arms = ("D1-SP", "D2-SP", "D1-SP-5", "D2-SP-5")
tol = 0.006

def audit_clock(result, inp):
    """Match positive simulated decision times to tape-independent event classes."""
    log, eps = result["log"], 1e-7
    t = [e["time"] for e in log if e["event"] in
         {"release","service","return","turnaround_complete","trip_start"}]
    for key, end in inp["deadlines"].items():
        start = inp["releases"][key]
        t.append(end)
        if end - start > 2 * eps:
            t.append((start + end)/2)
    scheduled = [0.]
    for now in sorted(t):
        if now > scheduled[-1] + eps:
            scheduled.append(now)
    actual = [e["time"] for e in result["epochs"]]
    np.testing.assert_allclose(scheduled[1:], actual, atol=eps, rtol=0)
    assert result["budget_seconds"] == .05
    assert {e["order"] for e in log if e["event"] in ("accept","reject")} == set(range(1,51))
    assert all(inp["releases"][str(e["order"])] - eps <= e["time"] <=
               inp["deadlines"][str(e["order"])] + eps
               for e in log if e["event"] in ("accept","reject"))
    return [e["elapsed_seconds"]*1000 for e in result["epochs"]]

def run(name, pattern, groups, reps, pairs):
    # States for a dynamic cargo order: 0 unserved; 1 served in both windows; 2 delivered late.
    status = np.full((32, reps, len(groups), 50), -1, int)
    late_forecast = np.zeros_like(status, dtype=bool)
    elapsed, delay, predicted_late = ([[] for _ in groups] for _ in range(3))
    for i, sample in enumerate(samples):
        inp = read(base/f"synthetic_{i:03}.json")
        upper = (sample["time_windows"][:,1].numpy().astype(float) - 10) * 60
        first = read(Path(f"experiments/ch5_20261210/fixed{i}.json"))["initial"]
        for j in range(reps):
            d = read(Path("experiments")/pattern.format(i=i, j=j))
            assert d["initial"] == first and d["rel"] == inp["releases"]
            assert d["types"] == sample["node_type"][:50].tolist()
            if "deadlines" in d:
                assert d["deadlines"] == inp["deadlines"]
            for k, arm in enumerate(groups):
                r = d["results"][arm]
                elapsed[k].extend(audit_clock(r, inp))
                accepted = {e["order"] for e in r["log"] if e["event"] == "accept"}
                s = {e["node"]: e for e in r["log"] if e["event"] == "service"}
                assert set(s) == accepted | {n+50 for n in accepted}
                assert all(s[n+50]["finish"] <= 360 + 1e-7 and
                           s[n]["start"] <= upper[n-1] + tol for n in accepted)
                for n in range(1,51):
                    if d["types"][n-1] or d["rel"][str(n)] == 0:
                        assert n not in accepted or s[n+50]["arrival"] <= upper[n+49] + tol
                        continue
                    state = 0
                    if n in accepted:
                        late = s[n+50]["arrival"] - upper[n+49]
                        state = 1 + int(late > tol)
                        if state == 2:
                            delay[k].append(late)
                            if "promises" in r:
                                at_acceptance = r["promises"][str(n)]["delivery_arrival"] > upper[n+49] + tol
                                late_forecast[i,j,k,n-1] = at_acceptance
                                predicted_late[k].append(at_acceptance)
                                if not at_acceptance:
                                    a = next(e for e in r["log"] if e["event"]=="accept" and e["order"]==n)
                                    assert any(e["event"]=="accept" and
                                               (a["vehicle"],a["trip"])==(e["vehicle"],e["trip"]) and
                                               a["sequence"] < e["sequence"] < s[n+50]["sequence"]
                                               for e in r["log"])
                    status[i,j,k,n-1] = state
    print(name, "status counts: unserved / on time / late; among late, predicted late at acceptance; delay mean/median/max (min); epochs/all>50/>51/>55 (ms)")
    for k, arm in enumerate(groups):
        x, t = status[:,:,k], np.array(elapsed[k])
        assert (x >= 0).sum() == 314 * reps
        print(arm, [int((x==a).sum()) for a in range(3)], sum(predicted_late[k]) if predicted_late[k] else "NA",
              np.round([np.mean(delay[k]), np.median(delay[k]), max(delay[k])],4),
              len(t), (t>50).sum(), (t>51).sum(), (t>55).sum())
    seed, count = (261210, 20000) if name=="Table 5-1" else (261211, 10000)
    ix = np.random.default_rng(seed).integers(0,32,(count,32))
    for left,right in pairs:
        u,v = status[:,:,left],status[:,:,right]
        print(groups[left], "to", groups[right], "matrix in same status order")
        print(np.histogram2d(u.ravel(), v.ravel(), bins=[[-.5,.5,1.5,2.5]]*2)[0].astype(int))
        if groups[right].endswith("-5"):
            print("Late in second arm, already late in forecast; by state in first arm",
                  [int(np.sum((u==state) & (v==2) & late_forecast[:,:,right])) for state in range(3)])
        delta = (v==1).sum(axis=2) - (u==1).sum(axis=2)
        m = delta.mean(axis=1)
        print("on-time change by repeat, mean per scene, 95% CI, +/0/- scenes",
              delta.sum(axis=0), round(m.mean(),6), np.percentile(m[ix].mean(1),[2.5,97.5]),
              (m>0).sum(), (m==0).sum(), (m<0).sum())

run("Table 5-1", "ch5_20261210/fixed{i}.json", ("D0",)+arms[:2], 1, [(0,1),(1,2)])
run("Table 5-6", "revision_20261211/synthetic_{i}_0.json", arms, 1, [(0,1),(2,3)])
run("Tables 5-8/9/10", "ch5_stability_20261211/synthetic_{i}_{j}.json", arms, 5, [(0,1),(2,3)])
