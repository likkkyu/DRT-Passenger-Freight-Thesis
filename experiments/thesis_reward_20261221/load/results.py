from pathlib import Path
import json, numpy as np, pandas as pd

d = Path(__file__).resolve().parent
rows = []
for s in [241, 523, 809]:
    cases = json.loads((d / f"result_{s}.json").read_text())
    assert len(cases) == 64
    for i, r in enumerate(cases):
        for name, v in r.items():
            rows.append(
                dict(
                    scene=i,
                    seed=s,
                    method=name,
                    **{k: x for k, x in v.items() if k != "routes"},
                )
            )
df = pd.DataFrame(rows)
df.to_csv(d / "results.csv", index=False)
m = df.groupby(["method", "scene"]).mean().drop(columns=["seed", "J", "energy"])
print(m.groupby(level=0).mean().round(5).to_string())
for k in ["new", "old", "deadline", "zero", "count", "uniform"]:
    delta = m.loc["load"] - m.loc[k]
    idx = np.random.default_rng(261221955).integers(64, size=(20000, 64))
    alpha = 0.0125 if k == "new" else 0.025
    lo, hi = np.quantile(delta.to_numpy()[idx].mean(1), [alpha, 1 - alpha], axis=0)
    print("load minus", k)
    print(
        pd.DataFrame(
            dict(
                mean=delta.mean(),
                lo=lo,
                hi=hi,
                pos=(delta > 1e-6).sum(),
                neg=(delta < -1e-6).sum(),
            )
        )
        .loc[["util", "added", "shared", "total", "ontime", "co", "work", "km"]]
        .round(5)
        .to_string()
    )
