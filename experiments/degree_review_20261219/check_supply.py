import os, csv, gzip, numpy as np
from pathlib import Path

src = Path("experiments/trip_supply_20261213")
for f in ["runs", "flexible"]:
    a = {}
    with gzip.open(src / (f + ".csv.gz"), "rt") as g:
        for row in csv.DictReader(g):
            key = int(row["scene"]), int(row["rep"])
            arm = row["supply"][0] + row["arm"][-1]
            assert arm not in a.setdefault(key, {})
            v = lambda s: float(row[s])
            assert v("accepted") >= v("cargo") >= v("both") and v("base_n") == v(
                "pax"
            ) + v("unserved")
            a[key][arm] = [
                v(x)
                for x in "base_n pax paxok km overtime cargo both trip duration demand".split()
            ]
    ids = sorted({k[0] for k in a})
    assert len(ids) == 32 and len(a) == 960 and all(len(v) == 6 for v in a.values())

    def A(arm):
        return (
            np.array([a[sc, r][arm] for sc in ids for r in range(30)])
            .reshape(32, 30, -1)
            .transpose(2, 0, 1)
        )

    c = lambda v: v[3] + 13.4 * v[4] - 8 * v[5]
    z = lambda v: v[3] + 13.4 * v[4] - 8 * v[6]
    Y = A("f1") - A("l1")

    def b(x):
        return np.round([x.mean(), np.median(x), x.min(), x.max()], 5), [
            int(sum(x > 1e-7)),
            int(sum(abs(x) <= 1e-7)),
            int(sum(x < -1e-7)),
        ]

    for j in ("f1", "l1", "f2", "l2", "f3", "l3"):
        t = A(j)
        print(
            f,
            j,
            t.sum(axis=(1, 2)).round(2),
            np.round(100 * t[2].sum() / t[0].sum(), 5),
        )
    for i in "123":
        Z = A("f" + i) - A("l" + i)
        print(
            "diff",
            i,
            np.round(
                [Z[2].mean(), c(Z).mean(), z(Z).mean(), c(Z).sum() / Z[2].sum()], 6
            ),
        )
        for var, name in [
            (Z[2], "cover"),
            (c(Z), "gap"),
            (c(Y) - c(Z), "delta"),
            (z(Y) - z(Z), "dual"),
        ]:
            u = var.mean(1)
            loo = (u.sum() - u) / 31
            print(
                name,
                b(u),
                np.round([loo.min(), loo.max()], 5),
                ids[np.argmin(u)],
                ids[np.argmax(u)],
            )
            # Aggregate diagnostics only.
    print("price 8+10/h", np.mean(c(Y) + Y[8] / 6) / Y[2].mean(), Y[8].mean())
    if f == "runs":
        rng = np.random.default_rng(261212)
        ii = rng.integers(32, size=(10000, 32, 1))
        jj = rng.integers(30, size=(10000, 32, 30))
        g = lambda p: p[ii, jj].sum((1, 2))
        for q in [
            g(c(Y)) / 960,
            g(c(Y)) / g(Y[2]),
            g(Y[2]) / g(A("f1")[0]) * 100,
            g(c(Y) - c(Z)) / 960,
            g(z(Y) - z(Z)) / 960,
        ]:
            print("paired bootstrap", np.percentile(q, [2.5, 97.5]))
