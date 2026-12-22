"""Per-passenger road service replay and scenario-paired intervals."""
from road import HERE, RoadRouteEngine, audit_routes, read, torch, json, digest
from run import service, served
import numpy as np


def measure(engine, routes):
    c, s = engine.c, engine.s
    times = service(engine, routes, list(range(engine.n)))
    late = []
    excess = []
    for route in routes:
        prev = 0
        t = max(c["OPERATION_START"], s["time_windows"][route[0]-1][0]-engine.travel[0][route[0]])
        for node in route:
            arrival = t+engine.travel[prev][node]
            t = max(arrival, s["time_windows"][node-1][0])+c["SERVICE_TIME"]
            if node > engine.n and s["node_type"][node-1]==1:
                order = node-engine.n
                late.append(arrival>s["time_windows"][node-1][1]+1e-4)
                excess.append(times[order-1][1]-60*engine.travel[order][node])
            prev = node
    assert len(late)==len(times)>0
    waits, rides = np.array(list(times.values())).T
    pax = sum(x==1 for x in s["node_type"][:engine.n])
    ids = served(routes,engine.n)
    return dict(pax_rate=100*len(times)/pax, freight_rate=100*(len(ids)-len(times))/(engine.n-pax),
                served=len(ids), delay=waits.mean(), p90=np.quantile(waits,.9), p95=np.quantile(waits,.95),
                ride=rides.mean(), excess=np.mean(excess), late=100*np.mean(late)), times, ids


def main():
    folder = HERE/"road_results"
    plan = read(folder/"protocol.json")
    assert digest(HERE/"road.pt")==plan["scenarios"]
    data = torch.load(HERE/"road.pt",weights_only=True)["data"]
    seeds = [a for a in plan["arms"] if a.isdigit()]
    assert len(seeds)==3
    draws = np.random.default_rng(plan["seed"]).integers(0,32,(plan["draws"],32))
    summary = {}
    for stage in ("initial","final"):
        scenes = []
        for index in range(1,33):
            sample = data[index]
            engine = RoadRouteEngine(sample,plan["cfg"],plan["profile"],vehicles=9)
            rows = read(folder/f"scene_{index:03}.json")
            assert set(rows)==set(plan["arms"])
            metrics, times, ids = {}, {}, {}
            for arm, record in rows.items():
                routes = record[stage]["routes"]
                check = audit_routes(sample,routes,plan["cfg"],vehicles=9)
                cost = engine.cost(routes)
                assert check["valid"] and cost["completed"] == check["completed"]
                assert all(abs(v-record[stage]["cost"][k])<1e-7 for k,v in cost.items())
                metrics[arm],times[arm],ids[arm] = measure(engine,routes)
                metrics[arm].update(kwh=cost["energy"]/plan["cfg"]["ELECTRICITY_PRICE"],
                    seconds=record["seconds"] if stage=="initial" else record["wall"],
                    objective=cost["objective"])
            metrics["neural"] = {k:np.mean([metrics[a][k] for a in seeds]) for k in metrics[seeds[0]]}
            for ref in ("deadline","slack","passenger"):
                contrasts = []
                for a in seeds:
                    common = times[a].keys() & times[ref].keys()
                    assert common
                    delta = np.mean([np.subtract(times[a][j],times[ref][j]) for j in common],axis=0)
                    contrasts.append([*delta,len(common),ids[a]==ids[ref]])
                metrics["paired_"+ref] = dict(zip(("delay","ride","common","match"), np.mean(contrasts,axis=0)))
            scenes.append(metrics)
        output = {}
        for arm in scenes[0]:
            output[arm] = {}
            for key in scenes[0][arm]:
                x = np.array([row[arm][key] for row in scenes])
                output[arm][key] = [x.mean(),*np.quantile(x[draws].mean(axis=1),[.025,.975])]
        summary[stage] = output
        (HERE/f"{stage}_by_scene.json").write_text(json.dumps(scenes,allow_nan=False))
    (HERE/"quality.json").write_text(json.dumps(summary, indent=2,allow_nan=False))


if __name__ == "__main__":
    main()
