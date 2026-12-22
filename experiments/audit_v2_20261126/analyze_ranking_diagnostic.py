"""Replay submitted plans and estimate paired scenario effects with fixed seeds."""
import json
from pathlib import Path

import numpy as np

from run_equal_budget import setup, audit_config, audit

HERE = Path(__file__).resolve().parent
OUT = HERE/"ranking_diagnostic_n50"


def main():
    protocol=json.loads((OUT/"protocol.json").read_text())
    data,config,*_=setup(50)
    rng=np.random.default_rng(protocol["bootstrap_seed"])
    n=len(data)
    boot=rng.integers(0,n,(protocol["draws"],n))
    by_family={key:[] for key in ("trained","random","index")}
    late={key:0 for key in by_family}
    replayed=0
    for i,sample in enumerate(data):
        rows=json.loads((OUT/f"scene_{i:03d}.json").read_text())
        historical=json.loads((HERE/"equal_budget_formal_n50"/f"instance_{i:03d}.json").read_text())["methods"]
        assert set(rows)==set(protocol["labels"])
        for family in by_family:
            observations=[]
            for label,row in rows.items():
                if label.split("_")[0]!=family: continue
                if family=="trained":
                    assert row["actions"]==historical[label.split("_")[1]]["raw_actions"]
                for field,metric in (("actions","completed"),("final_actions","final_completed")):
                    if row[field] is None:
                        assert field=="final_actions" and row["seconds"]>3 and row[metric]==0
                        late[family]+=1
                    else:
                        checked=audit(sample,row[field],audit_config(config,50))
                        assert not checked["violations"] and not checked["unfulfilled"] and checked["completed"]==row[metric]
                        replayed+=1
                observations.append([row[k] for k in ("completed","final_completed","seconds","certificate_calls","candidates")])
            by_family[family].append(np.mean(observations,axis=0))
    arrays={k:np.array(v) for k,v in by_family.items()}
    result=dict(scenes=n,audited_plans=replayed,late_initials=late,
                fields=["initial_orders","deadline_orders","initial_seconds","mask_calls","real_candidates"],
                means={k:v.mean(0).tolist() for k,v in arrays.items()},contrasts={})
    for other in ("random","index"):
        delta=arrays["trained"]-arrays[other]
        result["contrasts"][other]=dict(delta=delta.mean(0).tolist(),
            paired_ci=np.percentile(delta[boot].mean(1),[2.5,97.5],axis=0).T.tolist())
    (OUT/"analysis.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
