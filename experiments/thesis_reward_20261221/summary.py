from pathlib import Path
import json, sys, pandas as pd, numpy as np

R = Path(__file__).resolve().parent


def report(split):
    rows = []
    for seed in [241, 523, 809]:
        cases = json.loads((R / f"{split}_{seed}.json").read_text())
        assert len(cases) == dict(validation=32, test=64)[split]
        for i, case in enumerate(cases):
            for k, d in case.items():
                for mode in ["raw", "guarded", "strict"]:
                    r = d if k == "deadline" else d[mode]
                    rows.append(
                        dict(
                            method=k,
                            mode=mode,
                            seed=seed,
                            scene=i,
                            fallback=d.get("fallback", 0),
                            **{a: b for a, b in r.items() if a != "routes"},
                        )
                    )
    df = pd.DataFrame(rows)
    df.to_csv(R / f"{split}_all.csv", index=False)
    for mode, g in df.groupby("mode"):
        m = g.groupby(["method", "scene"])[
            ["shared", "added", "total", "ontime", "km", "fallback"]
        ].mean()
        print(mode, m.groupby(level=0).mean().round(5).to_string())
        print("new minus reference, differences and intervals")
        for b in ["old", "deadline", "count", "uniform", "zero"]:
            z = m.loc["new"] - m.loc[b]
            samples = np.random.default_rng(261221951).integers(
                len(z), size=(20000, len(z))
            )
            alpha = 0.0125 if mode == "guarded" and b == "old" else 0.025
            lo, hi = np.quantile(
                z.to_numpy()[samples].mean(1), [alpha, 1 - alpha], axis=0
            )
            print(
                b,
                [
                    (
                        key,
                        *(round(float(x), 4) for x in (z.mean().iloc[j], lo[j], hi[j])),
                    )
                    for j, key in enumerate(z.columns[:4])
                ],
            )


if __name__ == "__main__":
    report(sys.argv[1])
