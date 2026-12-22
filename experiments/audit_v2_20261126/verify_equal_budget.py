"""Post-run verification of the frozen equal-budget archive; no reruns, no editing protocol."""
import argparse, hashlib, json, math
from pathlib import Path
from statistics import mean
import numpy as np

ROOT=Path(__file__).resolve().parents[2]

def verify(run):
    plan=json.loads((run/'protocol.json').read_text())
    status=json.loads((run/'status.json').read_text())
    assert status == {'status':'completed', 'cases':len(plan['indices'])} and not plan['pilot']
    assert len(set(plan['indices']))==len(plan['indices'])
    assert {p.name for p in run.glob('instance_*.json')}=={f'instance_{i:03d}.json' for i in plan['indices']}
    snapshot = ROOT / 'experiments/audit_v2_20261126/source_snapshot_20261126'
    for name, expected in plan['source_sha256'].items():
        candidates = (snapshot / name, ROOT / name)
        assert any(path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == expected
                   for path in candidates), f'Frozen source unavailable: {name}'
    labels=['insertion',*plan['model_sha256']]
    rows=[json.loads((run/f'instance_{i:03d}.json').read_text()) for i in plan['indices']]
    assert [r['instance'] for r in rows]==plan['indices']
    records={label:[] for label in labels}
    audited=0
    for row in rows:
        assert set(row['methods'])==set(labels)
        for label,r in row['methods'].items():
            assert r['raw_seconds']>=0 and math.isfinite(r['raw_seconds'])
            assert not r['raw_audit']['violations'] and not r['raw_audit']['unfulfilled']
            assert 0<=r['raw_audit']['completed']<=plan['size'] and r['raw_audit']['completed']+r['raw_audit']['rejected']==plan['size']
            audited+=1
            if r['timely']:
                assert r['chosen_seconds']<=plan['deadline_seconds'] and r['raw_seconds']<=r['chosen_seconds']
                assert not r['audit']['violations'] and not r['audit']['unfulfilled']
                assert r['audit']['completed']+r['audit']['rejected']==plan['size'] and r['audit']['completed']==r['cost']['completed']
                assert math.isfinite(r['cost']['objective'])
                assert r['audit']['completed']>=r['raw_audit']['completed']
                if not r['search_timely']:
                    assert r['actions']==r['raw_actions']
                audited+=1
            else:
                assert r['raw_seconds']>plan['deadline_seconds'] and 'audit' not in r and 'cost' not in r
            records[label].append(r)
    n=len(rows); factor=100/plan['size']; rng=np.random.default_rng(20261126); boot=rng.integers(0,n,size=(20000,n))
    result={'status':'passed','size':plan['size'],'instances':n,'deadline':plan['deadline_seconds'],'archived_raw_final_audit_records_verified':audited,'source_hashes_verified':len(plan['source_sha256']),'methods':{}}
    final={}
    raw={}
    for label,rr in records.items():
        raw[label]=np.array([r['raw_audit']['completed']*factor if r['raw_seconds']<=plan['deadline_seconds'] else 0 for r in rr])
        final[label]=np.array([r['audit']['completed']*factor if r['timely'] else 0 for r in rr])
        d=final[label]-raw[label]
        result['methods'][label]={'raw_available':sum(r['raw_seconds']<=plan['deadline_seconds'] for r in rr),'final_available':sum(r['timely'] for r in rr),'raw_coverage_pct':float(raw[label].mean()),'final_coverage_pct':float(final[label].mean()),'lns_gain_pp':float(d.mean()),'lns_gain_ci95':np.quantile(d[boot].mean(1),[.025,.975]).tolist(),'mean_raw_seconds':mean(r['raw_seconds'] for r in rr),'mean_iterations':mean(r['iterations'] for r in rr),'mean_chosen_seconds_conditional':mean(r['chosen_seconds'] for r in rr if r['timely']) if any(r['timely'] for r in rr) else None}
    nraw=np.stack([raw[k] for k in labels[1:]]).mean(0); nfinal=np.stack([final[k] for k in labels[1:]]).mean(0)
    delta=nfinal-final['insertion']; d=nfinal-nraw
    result['neural_fixed_model_average']={'raw_coverage_pct':float(nraw.mean()),'final_coverage_pct':float(nfinal.mean()),'lns_gain_pp':float(d.mean()),'lns_gain_ci95':np.quantile(d[boot].mean(1),[.025,.975]).tolist(),'versus_insertion_final_pp':float(delta.mean()),'versus_insertion_final_ci95':np.quantile(delta[boot].mean(1),[.025,.975]).tolist()}
    original=json.loads((run/'analysis.json').read_text()); assert math.isclose(original['neural_coverage_pct'],nfinal.mean()) and math.isclose(original['insertion_coverage_pct'],final['insertion'].mean())
    (run/'VERIFICATION.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('run',type=Path);verify(parser.parse_args().run)
