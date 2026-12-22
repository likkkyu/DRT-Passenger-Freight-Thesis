"""Audit the main six groups and planned vehicle concurrency. Run from repository root."""

import pandas as pd
import numpy as np
from pathlib import Path

src = Path("experiments")
p = pd.read_csv(src / "sz_replan_20261212/trips.csv.gz").query("mode=='P'")


def peak(w):
    return max(
        int(((w.depart <= t) & (t < w.depart + w.duration + 5)).sum()) for t in w.depart
    )


z = pd.Series({(i, a): peak(g) for (i, a), g in p.groupby(["scene", "arm"])}).unstack()
print(
    "planned peak sums and change counts",
    z[["frozen", "buffer"]].sum(),
    (z.buffer - z.frozen).value_counts(),
)
r = pd.read_csv(src / "dynamic_calibrated_20261212/runs.csv").query(
    "cv==0.2 and reserve==0"
)
assert len(r) == 5760 and not r.duplicated(["arm", "scene", "rep"]).any()
print("aggregates / 960 runs")
print(
    r.groupby("arm")[["paxok", "trip", "overtime", "km", "cargo", "both"]]
    .sum()
    .to_string()
)
q = (
    r[r.scene.isin(z.index[z.buffer == z.frozen])]
    .groupby("arm")[["overtime", "trip"]]
    .sum()
)
print("same planned peak, overrun %", q.overtime / q.trip * 100)
print("examine prices")
x = pd.read_csv("experiments/promise_floor_20261213/runs.csv.gz")
k = (
    np.array([94, 92, 98, 104]) * 0.8576 / 100 + np.array([75, 152, 211, 242]) / 1000
).mean()
print(k)
for lead in [-1, 0]:
    z = x[x.lead == lead].set_index(["scene", "rep", "arm", "reserve"])
    a = z.xs(("B1", 0), level=("arm", "reserve")).sort_index()
    lev = {}
    for arm, r in [("B2", 10), ("B3", 20)]:
        b = z.xs((arm, r), level=("arm", "reserve")).sort_index()
        assert a.index.equals(b.index)
        d = (b.select_dtypes("number") - a.select_dtypes("number")).sum(
            numeric_only=True
        )
        lev[arm] = d
        print(lead, arm, d[["cargo", "both", "km", "duration", "overtime"]].to_dict())
        for km in [k, 1.002]:
            for w in [0, 10]:
                c = d.km * km + d.overtime * 13.4 + d.duration * w / 60
                print(
                    km,
                    w,
                    "c,full,timely",
                    np.round(
                        [
                            c / 960,
                            c / d.cargo,
                            c / d.both,
                            (8 * d.cargo - c) / 960,
                            (8 * d.both - c) / 960,
                        ],
                        6,
                    ),
                )
    d = lev["B3"] - lev["B2"]
    print("B3vsB2", lead, d[["cargo", "both", "km", "duration", "overtime"]].to_dict())
    for w in [0, 10]:
        c = d.km * k + d.overtime * 13.4 + d.duration * w / 60
        print("indifferent", w, c / d.cargo, c / d.both)
