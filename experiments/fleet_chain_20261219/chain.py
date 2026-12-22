"""Re-use the archived B plans, road field, notification clock and online decision engine."""

import os, sys, json, runpy, gzip, time, hashlib, csv, copy
from pathlib import Path
from multiprocessing import Pool
from schedule import HERE, duties

O = HERE.parent / "promise_floor_20261213"
sys.path.insert(0, str(O))
base = runpy.run_path(str(O / "run.py"), run_name="notification_entry")
Floor = base["Floor"]
sim = base["orig"]
plan = duties()
assert plan == {
    int(k): v for k, v in json.loads((HERE / "duties.json").read_text()).items()
}


class DutySimulator(Floor):
    # The archived simulator uses vehicle_id as the immutable trip key.
    # This additional gate enforces reuse of the physical unit without re-keying the traffic.
    def _dispatch_ready(self, now):
        blocked = []
        for k, pre in enumerate(self.duty["prev"]):
            v = self.vehicles[k]
            if (
                pre != -1
                and self.vehicles[pre].phase != "depot"
                and v.phase == "reserved_at_depot"
            ):
                blocked.append(v)
                v.phase = "blocked_on_previous_trip"
        try:
            super()._dispatch_ready(now)
        finally:
            for v in blocked:
                assert v.phase == "blocked_on_previous_trip"
                v.phase = "reserved_at_depot"

    def _guard_candidate(self, now, vehicle, certificate, source, route):
        if not super()._guard_candidate(now, vehicle, certificate, source, route):
            return False
        cutoff = self.duty["limits"][vehicle.vehicle_id]
        return (
            not self.guard
            or cutoff is None
            or certificate.returned + 5.0 <= cutoff + 0.0060001
        )


sim.Online = DutySimulator
ARMS = [
    ("B1", 0, False),
    ("B2", 10, False),
    ("B3", 20, False),
    ("B2", 10, True),
    ("B3", 20, True),
]


def run_one(i, j, arm, reserve, guard, fast=True):
    p = plan[i]
    DutySimulator.duty = p
    DutySimulator.guard = guard
    x = base["trial"](i, j, arm, reserve, 0, fast)
    x.update(guard=guard, prev=p["prev"], unit=p["unit"], lead=0)
    d, r = [
        {e["trip"]: e["time"] for e in x["log"] if e["event"] == ev}
        for ev in ["trip_start", "return"]
    ]
    assert len(d) == len(r) == len(x["unit"])
    for k, t in enumerate(p["planned"]):
        pred = p["prev"][k]
        assert abs(d[k] - max(t, r[pred] + 5 if pred != -1 else 0)) < 1e-6
    return x


def test():
    for i, j in [(77, 0), (41, 2), (93, 0), (6, 4)]:
        for a, b, g in ARMS:
            x = run_one(i, j, a, b, g)
            y = run_one(i, j, a, b, g, False)
            assert x == y, (i, j, a, b, g)
            print(
                i,
                j,
                a,
                g,
                len(x["choices"]),
                [
                    round(e["time"] - plan[i]["planned"][e["trip"]], 3)
                    for e in x["log"]
                    if e["event"] == "trip_start"
                ],
            )


def run_job(key):
    i, j = key
    path = HERE / "raw" / f"{i:03}_{j:02}.json.gz"
    if path.exists():
        with gzip.open(path) as f:
            rows = json.load(f)
        assert [(x["arm"], x["reserve"], x["guard"]) for x in rows] == ARMS and all(
            (x["i"], x["rep"]) == key for x in rows
        )
        return "existing"
    rows = [run_one(i, j, *z) for z in ARMS]
    tmp = path.with_suffix(".partial")
    with gzip.open(tmp, "wt", compresslevel=5) as f:
        json.dump(rows, f, separators=(",", ":"), allow_nan=False)
    tmp.replace(path)
    return "new"


if __name__ == "__main__":
    if "test" in sys.argv:
        test()
    else:
        todo = [
            (i, j)
            for i in sorted(plan, key=lambda u: plan[u]["fleet"] - len(plan[u]["unit"]))
            for j in range(30)
        ]
        t = time.monotonic()
        with Pool(4) as pool:
            for n, flag in enumerate(pool.imap_unordered(run_job, todo), 1):
                if n == 1 or n % 40 == 0:
                    print(n, flag, round(time.monotonic() - t, 2), flush=True)
