"""Measure first active search opportunities without changing logged decisions."""
from collections import defaultdict
from dynamic import archive, THESIS, HERE, read, json, np
from dynamic_events import DynamicSimulator


class Observed(DynamicSimulator):
    def _enumerate_candidates(self, now, order):
        options = super()._enumerate_candidates(now, order)
        if self.release_map[order] > 0:
            self.first.setdefault(order, len(options))
        return options


def main():
    samples = archive.torch.load(archive.ARCHIVE/"cases.pt", weights_only=True)["data"]
    metrics = defaultdict(list)
    for folder in (THESIS/"raw_start_20261207", archive.OUT):
        plan = read(folder/"protocol.json")
        for i, sample in enumerate(samples):
            meta = read(archive.ARCHIVE/f"synthetic_{i:03}.json")
            releases = {int(k): v for k,v in meta["releases"].items()}
            deadlines = {int(k): v for k,v in meta["deadlines"].items()}
            for row in read(folder/f"scene_{i:03}.json"):
                engine = archive.ThresholdEngine(sample, plan["physical_config"],plan["profile"],4,vehicles=5)
                routes = row["routes"]+[()]*(5-len(row["routes"]))
                sim = Observed(engine,releases,routes,row["policy"],minimum_orders=4,
                               turnaround=5,answer_deadlines=deadlines,admission="hold_50",
                               plan_pool_size=1,scheduling="earliest",wait_for_initial_pickup=True)
                sim.release_map = releases
                sim.first = {}
                log = sim.run()
                assert json.loads(json.dumps(log)) == row["log"]
                services = {e["node"]: e for e in log if e["event"]=="service"}
                passengers = [j for j in services if j<=50 and engine.s["node_type"][j-1]==1]
                wait = [services[j]["start"] - 60*(engine.s["time_windows"][j-1][0]-
                        engine.c["OPERATION_START"]) for j in passengers]
                ride = [services[j+50]["start"]-services[j]["finish"] for j in passengers]
                assert min(wait)>-.006 and min(ride)>=0
                label = f'{plan["lns_iterations"]}_{row["policy"]}_{row["constructor"]}'
                metrics[label].append(dict(scene=i, checks=len(sim.first), candidates=sum(sim.first.values()),
                    feasible=sum(v>0 for v in sim.first.values()), wait=np.mean(wait), ride=np.mean(ride)))
    assert len(metrics)==8 and all(len(v)==32 for v in metrics.values())
    (HERE/"replay.json").write_text(json.dumps(metrics, allow_nan=False))


if __name__ == "__main__":
    main()
