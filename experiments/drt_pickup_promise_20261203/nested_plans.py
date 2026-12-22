"""Compare archived plans under nested pickup promises without new search."""
import json
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
FORMAL = HERE / "formal"


def compare():
    protocol = json.loads((FORMAL / "protocol.json").read_text())
    budgets = protocol["budgets"]
    assert budgets == [0, 5, 10, None]
    assert len(set(protocol["indices"])) == len(protocol["indices"]) == 32
    decisions = []
    for index in protocol["indices"]:
        arms = json.loads((FORMAL / f"scene_{index:03}.json").read_text())
        prior = HERE.parent / "drt_energy_20261202/formal" / f"scene_{index:03}.json"
        passengers = {int(key) for key in json.loads(prior.read_text())["pax"]["passengers"]}
        best = None
        for budget in budgets:
            row = arms[str(budget)]
            plan = row["shared"]
            requests = set(plan["accepted"])
            assert passengers <= requests and len(requests - passengers) == row["cargo"]
            assert budget is None or plan["max_delay"] <= budget + .006001
            if best is None or row["cargo"] > best["cargo"]:
                best = dict(cargo=row["cargo"], source=budget)
            decisions.append(dict(scene=index, budget=budget, independent=row["cargo"], **best))
    return decisions


if __name__ == "__main__":
    decisions = compare()
    for budget in [0, 5, 10, None]:
        rows = [row for row in decisions if row["budget"] == budget]
        print(budget, mean(row["independent"] for row in rows),
              mean(row["cargo"] for row in rows),
              sum(row["cargo"] > row["independent"] for row in rows))
    (HERE / "nested_plan_selection.json").write_text(json.dumps(decisions, indent=2) + "\n")
