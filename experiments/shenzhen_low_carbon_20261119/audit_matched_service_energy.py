"""Revalue the frozen matched routes and replay order-level service clocks."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import torch


HERE = Path(__file__).resolve().parent
ROAD = HERE.parent / "shenzhen_real_road_20261112"
RUN = HERE / "matched_formal_20261126"
POOL = ROAD / "road_native_formal_test_v1_seed2026111401_n128.pt"
PLAN = ROAD / "formal_p1_v1/plan.json"


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replay(sample, keep, routes, cfg):
    n, m = len(sample["loc"]) // 2, len(keep)
    visit = [0, *[i + 1 for i in keep], *[n + i + 1 for i in keep]]
    windows = sample["time_windows"]
    distance, travel = sample["road_distance_matrix_km"], sample["road_travel_time_matrix_hours"]
    terms = np.zeros(3)
    service = {}
    for route in routes:
        nodes = [visit[i] for i in route]
        assert len(nodes) >= 8
        first = nodes[0]
        clock = max(cfg["OPERATION_START"], windows[first - 1][0] - travel[0][first])
        previous, load = 0, np.zeros(2)
        pickups = {}
        for node in [*nodes, 0]:
            terms += distance[previous][node] * np.array([1, *load])
            arrival = clock + travel[previous][node]
            if node == 0:
                assert not pickups and np.allclose(load, 0)
                break
            index = node - 1
            order = index % n
            start = max(arrival, windows[index][0])
            clock = start + cfg["SERVICE_TIME"]
            if node <= n:
                assert order not in pickups and order not in service
                pickups[order] = clock
            else:
                pickup_end = pickups.pop(order)
                assert order not in service
                service[order] = [max(0, 60 * (arrival - windows[index][1])),
                                  60 * (start - pickup_end)]
            load += [sample["demand_passenger"][index], sample["demand_cargo"][index]]
            previous = node
    assert set(service) == set(keep) and m == len(service)
    return terms, service


def main(output):
    protocol = read(RUN / "protocol.json")
    summary = read(RUN / "analysis/summary.json")
    assert digest(POOL) == protocol["test_pool_sha256"]
    assert digest(PLAN) == protocol["sources"][str(PLAN.relative_to(HERE.parents[1]))]
    assert digest(RUN / "protocol.json") == summary["protocol_sha256"]
    cfg = read(PLAN)["physical_config"]
    assert cfg["ELECTRICITY_PRICE"] == 1
    samples = torch.load(POOL, map_location="cpu", weights_only=True)["data"]
    assert len(samples) == 128
    weights = [cfg["PASSENGER_CAPACITY"] * cfg["PASSENGER_WEIGHT_KG"],
               cfg["CARGO_CAPACITY"] * cfg["CARGO_UNIT_WEIGHT_KG"]]
    energy_coeff = cfg["ENERGY_BASE"] * np.array([1, *(np.array(weights) / cfg["ENERGY_WEIGHT_REF"])])
    assert len(summary["input_sha256"]) == len(samples)
    records = []
    for i, tensor_sample in enumerate(samples):
        path = RUN / f"instance_{i:03d}.json"
        assert digest(path) == summary["input_sha256"][path.name]
        row = read(path)
        sample = {k: v.tolist() if hasattr(v, "tolist") else v for k, v in tensor_sample.items()}
        keep = row["matched_orders"]
        record = {"instance": i}
        for arm in ("shared", "separated"):
            result = row["matched"][arm]
            assert result["audit"]["valid"] and result["accepted"] == list(range(len(keep)))
            terms, service = replay(sample, keep, result["routes"], cfg)
            assert np.allclose([terms[0], terms @ energy_coeff],
                               [result["cost"]["distance"], result["cost"]["energy"]], rtol=1e-9)
            record[arm] = {"terms": terms.tolist(), "classes": {}}
            for kind, code in (("passenger", 1), ("cargo", 0)):
                values = np.array([v for i, v in service.items() if sample["node_type"][i] == code])
                assert len(values)
                record[arm]["classes"][kind] = dict(
                    orders=len(values), late_orders=int(np.count_nonzero(values[:, 0] > 1e-8)),
                    lateness_min=float(values[:, 0].sum()),
                    mean_onboard_min=float(values[:, 1].mean()),
                    max_onboard_min=float(values[:, 1].max()))
        records.append(record)

    boot = np.random.default_rng(20261126).integers(0, len(records), (20000, len(records)))

    def compare(a, b):
        delta = a - b
        return dict(shared=float(a.mean()), separated=float(b.mean()), difference=float(delta.mean()),
                    ci95=np.quantile(delta[boot].mean(1), [.025, .975]).tolist(),
                    decrease_equal_increase=[int(np.count_nonzero(mask)) for mask in
                                             (delta < -1e-8, abs(delta) <= 1e-8, delta > 1e-8)])

    service = {kind: {key: compare(*[np.array([r[arm]["classes"][kind][key] for r in records])
                                    for arm in ("shared", "separated")])
                      for key in ("late_orders", "lateness_min", "mean_onboard_min", "max_onboard_min")}
               for kind in ("passenger", "cargo")}
    shared, separated = (np.array([r[arm]["terms"] for r in records])
                         for arm in ("shared", "separated"))
    energy = []
    for p in (0, .5, 1, 2):
        for c in (0, .5, 1, 2):
            coeff = energy_coeff * [1, p, c]
            entry = compare(shared @ coeff, separated @ coeff)
            energy.append(dict(passenger_multiplier=p, cargo_multiplier=c,
                               reduction_pct=-100*entry["difference"]/entry["separated"], **entry))
    result = dict(scope="Fixed-route revaluation under the same accepted orders, without reoptimization",
                  scenarios=len(records), routes_replayed=2*len(records), pool_sha256=digest(POOL),
                  matched_summary_sha256=digest(RUN / "analysis/summary.json"),
                  service=service, energy_grid=energy, records=records)
    with output.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
    print(json.dumps({**service, "range_energy_reduction_pct":
                      [min(x["reduction_pct"] for x in energy), max(x["reduction_pct"] for x in energy)]},
                     indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)
