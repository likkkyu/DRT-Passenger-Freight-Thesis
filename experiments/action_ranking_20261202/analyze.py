"""Scene-paired estimates conditional on the frozen models."""
import json
from pathlib import Path

import numpy as np

base = Path(__file__).resolve().parent/"formal"
plan = json.loads((base/"protocol.json").read_text())
draw = np.random.default_rng(plan["bootstrap_seed"]).integers(plan["cases"], size=(plan["draws"],plan["cases"]))
names = ["J", "completed", "passengers", "cargo", "raw_cost", "seconds", "final_J", "final_completed"]
cases = {family:[] for family in ("trained","random","nearest")}
for i in range(plan["cases"]):
    rows = json.loads((base/f"scene_{i:03}.json").read_text())
    for family, values in cases.items():
        group = [v for k,v in rows.items() if k.startswith(family+"_")]
        assert len(group) == (1 if family == "nearest" else 3)
        obs = []
        for row in group:
            a,b = row["initial"], row["final"]
            assert b["objective"] <= a["objective"]+1e-5
            obs.append([a["objective"],a["completed"],a["passengers"],a["completed"]-a["passengers"],
                        a["raw_cost"],row["seconds"],b["objective"],b["completed"]])
        values.append(np.mean(obs,axis=0))
output = {"means":{k:dict(zip(names,np.mean(v,axis=0))) for k,v in cases.items()},"initial_J_contrasts":{}}
for comparator in ("random","nearest"):
    diff = np.asarray(cases["trained"])[:,0]-np.asarray(cases[comparator])[:,0]
    output["initial_J_contrasts"][comparator] = dict(mean=diff.mean(), interval975=np.quantile(diff[draw].mean(axis=1),[.0125,.9875]).tolist(),
                                                       wins=int((diff<0).sum()),ties=int((diff==0).sum()))
(base/"analysis.json").write_text(json.dumps(output,indent=2))
print(json.dumps(output,indent=2))
