from pathlib import Path
import sys, random, time

R = Path(__file__).resolve().parent
sys.path.insert(0, str(R.parent / "thesis_static_lab_20261221"))
from guard import *
import numpy as np

p = read(D / "data/profile.json")
c = setup(p, 575)


def fresh(seed, n):
    rows = MCVRPPDTWDataset(num_samples=n, graph_size=50, seed=seed).data
    assert not {fp(x) for x in rows}.intersection(
        i for v in read(D / "data/manifest.json").values() for i in v["ids"]
    )
    return rows


def pool(x, seed):
    rng = random.Random(seed)
    t = time.monotonic()
    e = RouteEngine(x, c, p)
    clk = schedule(e)
    ref = operate(x, [], c, p, 5)
    pax = ref["original"]
    goods = sorted(
        [i for i in range(1, 51) if e.s["node_type"][i - 1] != 1],
        key=lambda i: (e.s["time_windows"][i - 1][1], i),
    )

    def valid(z, base):
        if e.route(z) is None:
            return False
        times, late = clk(z)
        return not late and all(
            v[0] >= base[i][0] - 1e-4
            and max(a - b for a, b in zip(v, base[i])) <= 5 / 60 + 1e-4
            for i, v in times.items()
        )

    def variants(r, deadline):
        base = clk(r)[0]
        bank = {r, deadline}
        level = [r]
        for depth in range(3):
            options = {}
            for u in level:
                for o in goods:
                    if o in u:
                        continue
                    for i in range(len(u) + 1):
                        v = u[:i] + (o,) + u[i:]
                        for j in range(i + 1, len(v) + 1):
                            z = v[:j] + (o + 50,) + v[j:]
                            if valid(z, base):
                                key = tuple(sorted(set(z).intersection(goods)))
                                if (
                                    key not in options
                                    or e.route(z)["distance"]
                                    < e.route(options[key])["distance"]
                                ):
                                    options[key] = z
            level = sorted(options.values(), key=lambda z: e.route(z)["distance"])[:4]
            bank.update(level)
            if not level:
                break
        return sorted(bank)

    groups = [variants(r, z) for r, z in zip(pax, ref["shared"])]
    extra = set(ref["extra"])
    byshare = [o for z in ref["shared"] for o in z if o in goods]
    for j in range(10):
        order = goods.copy()
        if j:
            rng.shuffle(order)
        if j % 2:
            order = [o for o in order if o not in byshare]
        extra.update(build(RouteEngine(x, c, p, vehicles=9 - len(pax)), order))
    return dict(
        original=pax,
        groups=groups,
        extra=sorted(extra),
        ref=ref,
        goods=goods,
        seconds=time.monotonic() - t,
    )


if __name__ == "__main__":
    name = sys.argv[1]
    rows = (
        dataset("train")
        if name == "train"
        else fresh(
            {"validation": 261221911, "test": 261221912, "dev": 261221903}[name],
            dict(validation=32, test=64, dev=4)[name],
        )
    )
    folder = R / name
    folder.mkdir(exist_ok=True)
    for i, x in enumerate(rows):
        dest = folder / f"{i:03d}.json"
        if not dest.exists():
            dump(dest, dict(id=fp(x), **pool(x, 91230 + i)))
        if i % 16 == 0:
            print(name, i, read(dest)["seconds"], flush=True)
