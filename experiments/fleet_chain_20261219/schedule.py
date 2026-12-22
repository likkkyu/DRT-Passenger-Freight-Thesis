"""Fixed passenger duty chains using only nominal times, before the traffic draws."""

import csv, gzip, json, collections, pathlib

HERE = pathlib.Path(__file__).resolve().parent


def duties():
    data = collections.defaultdict(dict)
    with gzip.open(HERE.parent / "sz_replan_20261212/trips.csv.gz", "rt") as f:
        for v in csv.DictReader(f):
            if v["arm"] == "buffer" and v["mode"] == "P":
                t = float(v["depart"])
                k = int(v["trip"])
                i = int(v["scene"])
                assert k not in data[i]
                data[i][k] = (t, t + float(v["duration"]))
    out = {}
    for i, times in sorted(data.items()):
        n = len(times)
        prev = [-1] * n
        unit = [-1] * n
        planned = [times[k][0] for k in range(n)]
        slots = []
        chains = []
        limits = [None] * n
        for k in sorted(times, key=lambda a: (planned[a], a)):
            at, end = times[k]
            if slots and min(slots) <= at:
                v = slots.index(min(slots))
                prev[k] = chains[v][-1]
                limits[prev[k]] = at
                chains[v].append(k)
                slots[v] = end + 5
            else:
                v = len(slots)
                slots.append(end + 5)
                chains.append([k])
            unit[k] = v
        peak = max(sum(a <= t < b + 5 for a, b in times.values()) for t in planned)
        assert len(chains) == peak
        out[i] = dict(
            unit=unit,
            prev=prev,
            planned=planned,
            finish=[times[k][1] for k in range(n)],
            chains=chains,
            limits=limits,
            fleet=peak,
        )
    assert len(out) == 32 and sum(len(q["unit"]) for q in out.values()) == 171
    return out


if __name__ == "__main__":
    a = duties()
    print("scene, fleet, duties, gap in minutes after turnaround")
    for k, v in a.items():
        if len(v["unit"]) > v["fleet"]:
            print(
                k,
                v["fleet"],
                v["chains"],
                [
                    round(x - v["finish"][j] - 5, 3)
                    for j, x in enumerate(v["limits"])
                    if x is not None
                ],
            )
    print("fleet", sum(v["fleet"] for v in a.values()))
    (HERE / "duties.json").write_text(json.dumps(a, indent=2))
