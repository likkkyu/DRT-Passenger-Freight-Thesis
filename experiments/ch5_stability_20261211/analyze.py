"""Summarize repeated wall-clock runs at the independent scenario level."""
from pathlib import Path
from itertools import combinations
import csv
import json
import numpy as np

root = Path(__file__).resolve().parent
arms = ['D1-SP', 'D2-SP', 'D1-SP-5', 'D2-SP-5']
read = lambda path: json.loads(path.read_text())
rows = []
sets = {arm: [] for arm in arms}
elapsed = {arm: [] for arm in arms}
for i in range(32):
    original = read(root.parent / 'revision_20261211' / f'synthetic_{i}_0.json')
    inputs = read(root.parents[1] / 'thesis_research_20261107' /
                  'dynamic_equal_epoch_budget_20261127' / f'synthetic_{i:03}.json')
    for rep in range(5):
        d = read(root / f'synthetic_{i}_{rep}.json')
        assert (d['scene'], d['repeat']) == (i, rep)
        assert all(d[k] == original[k] for k in ['initial','rel','types'])
        assert d['deadlines'] == inputs['deadlines'] and d['rel'] == inputs['releases']
        assert set(d['results']) == set(arms)
        for arm in arms:
            r = d['results'][arm]
            assert r['budget_seconds'] == .05 and r['cap'] == 5 and r['minimum'] == 4
            events = r['log']
            accepted = {e['order'] for e in events if e['event']=='accept'}
            service = {e['node']:e for e in events if e['event']=='service'}
            assert len(accepted) == r['completed'] == len(r['promises'])
            assert set(service) == accepted | {n+50 for n in accepted}
            assert all(service[n+50]['finish'] <= 360.0000001 for n in accepted)
            dynamic = {n for n in accepted if d['rel'][str(n)] > 0}
            assert len(dynamic) == r['dynamic_completed']
            cargo = sum(d['types'][n-1] == 0 for n in dynamic)
            shift = np.array([service[n]['start']-r['promises'][str(n)]['pickup_start']
                              for n in accepted if d['types'][n-1] == 1])
            assert np.allclose(sorted(shift),sorted(r['shifts'].values()))
            ms = np.array([e['elapsed_seconds']*1000 for e in r['epochs']])
            assert all(e['time']>0 for e in r['epochs'])
            if arm.endswith('-5'):
                assert max(shift) <= 5.0060001
            elapsed[arm].extend(ms)
            sets[arm].append(dynamic)
            rows.append(dict(scene=i, repeat=rep+1, arm=arm, position=list(d['results']).index(arm)+1,
                total=len(dynamic), pax=len(dynamic)-cargo, cargo=cargo, all_pax=len(shift),
                delay=np.maximum(shift,0).sum(), max_delay=max(shift), over5=sum(shift>5),
                over_tol=sum(shift>5.0060001), epochs=len(ms), over50=sum(ms>50),
                max_ms=max(ms), truncated=sum(e['search_truncated'] for e in r['epochs'])))
assert len(rows)==640
with (root/'runs.csv').open('w') as f:
    writer=csv.DictWriter(f,fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

def grid(key):
    return np.array([r[key] for r in rows]).reshape(32,5,4)

result = {}
for j,arm in enumerate(arms):
    pos=grid('position')[:,:4,j]
    assert np.all(np.sort(pos,axis=1)==np.arange(1,5))
    totals={key:grid(key)[:,:,j].sum(0) for key in
            ['total','pax','cargo','all_pax','over5','over_tol','epochs','over50','truncated','delay']}
    output={k:v.tolist() for k,v in totals.items()}
    output['mean_delay']=(totals['delay']/totals['all_pax']).tolist()
    output['pooled_delay']=totals['delay'].sum()/totals['all_pax'].sum()
    output['late_rate']=(totals['over50']/totals['epochs']*100).tolist()
    output['max_shift']=grid('max_delay')[:,:,j].max()
    output['max_ms']=max(elapsed[arm])
    output['p95']=np.percentile(elapsed[arm],95)
    for key in ['total','cargo','over_tol']:
        ranges=np.ptp(grid(key)[:,:,j],axis=1)
        output[key+'_changed']=np.flatnonzero(ranges).tolist()
        output[key+'_max_range']=int(ranges.max())
    output['set_changes']=[i for i in range(32) if len({frozenset(s) for s in sets[arm][i*5:i*5+5]})>1]
    result[arm]=output
    print(arm,{k:v for k,v in output.items() if k not in ('delay','truncated')})
indices=np.random.default_rng(261211).integers(0,32,size=(10000,32))
for a,b in [(0,1),(2,3),(0,2),(1,3)]:
    pair=arms[b]+' minus '+arms[a]
    result[pair]={}
    for key in ['total','pax','cargo']:
        v=grid(key)
        delta=v[:,:,b]-v[:,:,a]
        avg=delta.mean(1)
        ci=np.percentile(avg[indices].mean(1),[2.5,97.5])
        outcome=dict(repeat_delta=delta.sum(0).tolist(),mean=avg.mean(),ci=ci.tolist(),
                     signs=[int(sum(avg>0)),int(sum(avg==0)),int(sum(avg<0))],
                     sign_flips=int(sum((delta.min(1)<0)&(delta.max(1)>0))))
        result[pair][key]=outcome
        print(pair,key,outcome)
(root/'summary.json').write_text(json.dumps(result,indent=2))
for key in ['total','cargo']:
    means=grid(key).mean(axis=1)
    interaction=(means[:,3]-means[:,2])-(means[:,1]-means[:,0])
    result['interaction_'+key]=dict(mean=interaction.mean(),
        ci=np.percentile(interaction[indices].mean(1),[2.5,97.5]).tolist())
    print(key,result['interaction_'+key])
(root/'summary.json').write_text(json.dumps(result,indent=2))
