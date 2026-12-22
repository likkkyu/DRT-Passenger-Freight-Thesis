"""Conditional comparison of archived equal-time plans serving identical IDs."""
from run import (HERE, DEFAULT_POOL, DEFAULT_PLAN, read, RoadRouteEngine, audit_routes,
                 served, service, torch, np, json)


def main():
    folder = HERE / "equal_time"
    data = torch.load(DEFAULT_POOL, weights_only=True)["data"]
    plan = read(DEFAULT_PLAN)
    cfg = plan["physical_config"]
    rows = []
    for index in read(folder / "protocol.json")["indices"]:
        pair = read(folder / f"scene_{index:03}.json")
        sample = data[index]
        engine = RoadRouteEngine(sample, cfg, plan["normalization_profile"], vehicles=9)
        row = dict(index=index)
        for arm in ("neural", "insertion"):
            record = pair[arm]
            routes = record["routes"]
            assert record["timely"] and audit_routes(sample, routes, cfg, vehicles=9)["valid"]
            cost = engine.cost(routes)
            for key, value in cost.items():
                assert abs(record["cost"][key] - value) < 1e-7
            passengers = service(engine, routes, list(range(50)))
            wait, ride = np.array(list(passengers.values())).T
            row[arm] = dict(ids=served(routes, 50), passengers=len(passengers),
                            kwh=cost["energy"]/cfg["ELECTRICITY_PRICE"], km=cost["distance"],
                            wait=wait.mean(), ride=ride.mean(), ride90=np.quantile(ride, .9))
        rows.append(row)
    matched = [r for r in rows if r["neural"]["ids"] == r["insertion"]["ids"]]
    rng = np.random.default_rng(261207642)
    draws = rng.integers(len(matched), size=(20000, len(matched)))
    summary = dict(total=len(rows), matched=len(matched))
    for key in ("kwh", "km", "wait", "ride", "ride90"):
        values = np.array([[r[a][key] for a in ("neural", "insertion")] for r in matched])
        delta = values[:, 0] - values[:, 1]
        summary[key] = [*values.mean(axis=0), delta.mean(),
                        *np.quantile(delta[draws].mean(axis=1), [.025, .975])]
    print(summary)
    (folder/"paired_routes.json").write_text(json.dumps(dict(summary=summary, rows=rows), allow_nan=False))


if __name__ == "__main__":
    main()
