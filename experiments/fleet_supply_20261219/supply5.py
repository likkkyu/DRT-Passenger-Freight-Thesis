"""Read-only validation of Table 5-3b and the protected comparison in 5.5.4.
Run at the thesis project root. Requires pandas and NumPy. No optimisation runs.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd

base = Path("experiments/service_guard_20261213")
trips, orders = (pd.read_csv(base / f"{s}.csv") for s in ("trips", "orders"))
keys = ["arm", "scene", "rep", "veh"]
trips = trips.sort_values(keys + ["start"])
trips["phase"] = np.where(trips.groupby(keys).cumcount() > 0, "reuse",
                          np.where(trips.start == 0, "opening", "later_first"))
idx = keys + ["trip"]
data = orders.merge(trips[idx+["phase"]], on=idx, how="left", validate="many_to_one")
assert not data.phase.isna().any()
assert not data.duplicated(["arm","rep","scene","order"]).any()
assert (data.opening == data.phase.eq("opening")).all()
assert (data.finish <= 360 + 1e-7).all()
# replay.py checked pickup-window compliance on all service events.
freight = data.loc[(data.dyn == 1) & data["mode"].ne("pax")].copy()
freight["depot"] = 1 - freight.active
freight["served"] = 1
freight["ok"] = 1 - freight.late
freight["joint"] = freight["mode"].eq("joint").astype(int)
freight["joint_ok"] = freight.joint * freight.ok
freight["other_ok"] = freight.ok - freight.joint_ok
freight["separate_ok"] = freight.ok * freight["mode"].eq("separate")
freight["pure_ok"] = freight.ok * freight["mode"].eq("freight")
assert (freight.other_ok == freight.separate_ok + freight.pure_ok).all()
print("Three disjoint departure phases: minute zero / later first departure / after return.")
for i in range(32):
    raw = json.loads(Path(f"experiments/ch5_20261210/fixed{i}.json").read_text())
    known, confirmed = [], []
    for arm, result in raw["results"].items():
        accepted = [e for e in result["log"] if e["event"] == "accept"]
        known.append({e["order"] for e in accepted if raw["rel"][str(e["order"])] == 0})
        confirmed.append({e["order"] for e in accepted if e["time"] == 0})
        f = data[(data.arm==arm) & (data.rep==0) & (data.scene==i)]
        assert set(f[f.dyn==0].order) == known[-1]
        assert set(f[(f.dyn==0) & (f.opening==1)].order) == confirmed[-1]
        assert len(confirmed[-1]) * 2 == sum(map(len,raw["initial"]))
    assert all(x == known[0] for x in known) and all(x == confirmed[0] for x in confirmed)
phase = ["opening","later_first","reuse"]
for arm in ("D0","D1-SP","D2-SP"):
    x = trips[(trips.arm==arm) & (trips.rep==0)]
    y = data[(data.arm==arm) & (data.rep==0)]
    h = y[y.dyn==0]
    f = freight[(freight.arm==arm) & (freight.rep==0)]
    print(arm, "vehicles", len(x[["scene","veh"]].drop_duplicates()),
          "trips", x.phase.value_counts().reindex(phase).tolist())
    print("active cargo by departure phase", f[f.active==1].phase.value_counts().reindex(phase,fill_value=0).tolist())
    print("known at opening / confirmed at zero / passenger subsets", len(h), h.opening.sum(),
          len(h[h["mode"]=="pax"]), h.loc[h["mode"]=="pax","opening"].sum())
    print("dynamic passenger active / dynamic freight active, depot / departure phases / delivered, OK, joint OK",
          y.loc[(y.dyn==1)&(y["mode"]=="pax"),"active"].sum(), f.active.sum(), f.depot.sum(),
          f.phase.value_counts().reindex(phase,fill_value=0).tolist(), len(f), f.ok.sum(), f.joint_ok.sum())
cols = ["served","joint","ok","joint_ok","other_ok","separate_ok","pure_ok"]
def summary(arm):
    q = freight[(freight.arm==arm) & (freight.rep>0)]
    out = q.groupby(["scene","rep"])[cols].sum().reindex(
        pd.MultiIndex.from_product([range(32),range(1,6)], names=["scene","rep"]),fill_value=0)
    print(arm, out.sum().to_dict())
    return out
left, right = summary("D1-SP-5"), summary("D2-SP-5")
delta = (right-left).groupby("scene").mean()
seq = np.random.default_rng(261211).integers(0,32,(10000,32))
for name in ("ok","joint_ok","other_ok"):
    v = delta[name].to_numpy()
    print(name, "D2-D1 mean, 95% CI, +/0/- scenes", round(v.mean(),6),
          np.percentile(v[seq].mean(axis=1),[2.5,97.5]), (v>0).sum(), (v==0).sum(), (v<0).sum())
