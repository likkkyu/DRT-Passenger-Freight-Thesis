"""Scene-paired diagnostics for the 0 versus 50 iteration experiment."""
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'sz_confirm_20261218'
KEYS = ['1234', '4321', '8765', 'I']
SCENES = range(288,352)
POLICIES = ['B','T10','T20','T30','J2']


def read_source(folder, scene, rounds):
    jobs = json.loads((folder / f'plans/{scene}.json').read_text())
    with gzip.open(folder / f'results/{scene}.gz') as stream:
        reports = json.load(stream)
    index = {(row['key'],row['policy'],row['rep']): row for row in reports}
    assert len(index) == len(reports) == 80 * sum(not plan['bad'] for plan in jobs.values())
    assert set(jobs) == set(KEYS)
    for key in KEYS:
        plan = jobs[key]
        assert plan['steps'] == rounds
        ok = not plan['bad']
        requested = plan['passengers']
        count = plan['after']['completed']
        assert len(plan['ref']) <= 9 and all(len(r) >= 8 for r in plan['ref'])
        if ok:
            assert len(plan['buffer']) == len(plan['ref']) >= 2
        for policy in POLICIES:
            info = dict(scene=scene, rounds=rounds, key=key, policy=policy,
                        valid=int(ok), n=requested, initial_pct=100*plan['initial']['completed']/requested,
                        preplan_pct=100*count/requested, confirmed_pct=100*count/requested if ok else 0,
                        covered_pct=0., both=0., trips=0., money=0., money10=0., shared=0., extra_km=0.)
            if ok:
                group = [index[key,policy,rep] for rep in range(16)]
                for rep, r in enumerate(group):
                    assert r['scene']==scene and r['pax']==count and r['requested']==requested
                    assert 0 <= r['both'] <= r['cargo'] <= r['accepted'] <= 50-requested
                    assert 0 <= r['paxok'] <= count and r['trip']==len(plan['buffer'])
                    base = index[key,'B',rep]['pax_details']
                    current = r['pax_details']
                    assert set(base)==set(current) and len(base)==count
                    assert all(base[u][3]==current[u][3] for u in base)
                    assert r['loss']==sum(base[u][0]*(1-current[u][0]) for u in base)
                info.update(covered_pct=np.mean([r['paxok']*100/requested for r in group]),
                            trips=len(plan['buffer']), loss100=np.mean([r['loss']*100 for r in group]))
                for col in ['both','shared','money','money10','extra_km']:
                    info[col]=np.mean([r[col] for r in group])
            yield info


def paired_interval(series):
    v = np.asarray(series, dtype=float)
    assert np.isfinite(v).all() and len(v)>0
    indices = np.random.default_rng(26121821).integers(0,len(v),(20000,len(v)))
    lo, hi = np.quantile(v[indices].mean(axis=1), [.025,.975])
    return dict(scenes=len(v), estimate=v.mean(), lo=lo, hi=hi,
                increase=int((v>1e-9).sum()), decrease=int((v< -1e-9).sum()))


def read_plans():
    records = []
    comparisons = []
    for i in SCENES:
        zero = json.loads((HERE / f'plans/{i}.json').read_text())
        full = json.loads((SOURCE / f'plans/{i}.json').read_text())
        for rounds, jobs in [(0,zero),(50,full)]:
            insertion = jobs['I']
            if insertion['bad']:
                continue
            riders = {v for route in insertion['buffer'] for v in route if v <= 50}
            for key, candidate in jobs.items():
                if key == 'I' or candidate['bad']:
                    continue
                neural = {v for route in candidate['buffer'] for v in route if v <= 50}
                comparisons.append(dict(scene=i, rounds=rounds, key=key,
                                        same_riders=riders==neural,
                                        same_trips=len(insertion['buffer'])==len(candidate['buffer'])))
        for k, plan in zero.items():
            assert plan['ref']==full[k]['raw'] and plan['initial']==plan['after']==full[k]['initial']
            assert plan['cargo']==full[k]['cargo'] and plan['passengers']==full[k]['passengers']
            raw = {v for route in plan['ref'] for v in route if v <= 50}
            revised = {v for route in full[k]['ref'] for v in route if v <= 50}
            assert len(raw)==plan['initial']['completed']
            assert len(revised)==full[k]['after']['completed']
            trips = len(plan['ref'])
            records.append(dict(scene=i,key=k,raw_trips=trips,raw_violation=plan['raw_bad'],
                                initial_orders=len(raw),added_by_search=len(revised-raw),
                                removed_by_search=len(raw-revised),
                                raw_feasible=bool(trips) and plan['raw_bad']==0,
                                raw_feasible_2=trips>=2 and plan['raw_bad']==0,
                                too_few=trips<2,validated_0=not plan['bad'],validated_50=not full[k]['bad']))
    plans=pd.DataFrame(records)
    plans.to_csv(HERE/'feasibility.csv',index=False)
    matched=pd.DataFrame(comparisons)
    matched['both_match']=matched.same_riders & matched.same_trips
    matched.to_csv(HERE/'plan_matches.csv',index=False)
    print(matched.groupby('rounds').agg(pairs=('key','size'), same_riders=('same_riders','sum'),
                                         both_match=('both_match','sum')))
    print(plans.groupby('key')[['raw_feasible','raw_feasible_2','too_few','validated_0','validated_50']].sum())
    return plans


def report():
    for record in (HERE / 'design.sha256').read_text().splitlines():
        digest, path = record.split()
        assert hashlib.sha256((HERE/path).read_bytes()).hexdigest()==digest
    plans = read_plans()
    rows = [row for i in SCENES for folder,rounds in [(HERE,0),(SOURCE,50)]
            for row in read_source(folder,i,rounds)]
    data = pd.DataFrame(rows)
    assert len(data) == 64*8*5
    ref=pd.read_csv(SOURCE / 'all_scenes.csv').set_index(['scene','key','policy']).sort_index()
    seen=data[data.rounds==50].set_index(['scene','key','policy']).sort_index()
    assert ref.index.equals(seen.index)
    assert np.allclose(ref.served_pct,seen.covered_pct) and np.allclose(ref.both,seen.both)
    common=plans.groupby('scene')[['validated_0','validated_50']].all().all(axis=1)
    print('Common scenes:',common.sum(),' 0-round replays:',80*plans.validated_0.sum())
    data['common'] = data.scene.isin(common[common].index)
    data['method'] = np.where(data.key=='I','Insertion','DRL')
    data.to_csv(HERE/'scene_metrics.csv',index=False)
    summary=[]; contrasts=[]
    for name,sub in [('all',data),('common',data.loc[data.common])]:
        metrics=['initial_pct','preplan_pct','confirmed_pct','covered_pct','trips','both','shared','money','money10','extra_km','valid']
        if name=='common':
            metrics.append('loss100')
        group=sub.groupby(['scene','rounds','method','policy'])[metrics].mean()
        means=group.groupby(['rounds','method','policy']).mean().reset_index()
        summary.append(means.assign(scope=name,scenes=sub.scene.nunique()))
        print(name,means[means.policy.isin(['J2','T10','B'])].round(5).to_string(index=False))
        for metric in metrics:
            pivot=group[metric].unstack(['rounds','method','policy'])
            for method in ['DRL','Insertion']:
                change = pivot[50,method,'J2']-pivot[0,method,'J2']
                contrasts.append(dict(scope=name,metric=metric,contrast=method+' 50-0 J2',**paired_interval(change)))
            for rounds in [0,50]:
                change = pivot[rounds,'DRL','J2'] - pivot[rounds,'Insertion','J2']
                contrasts.append(dict(scope=name,metric=metric,contrast=f'D-I {rounds} J2',**paired_interval(change)))
                if name=='common' and metric in ['loss100','both','covered_pct']:
                    for method in ['DRL','Insertion']:
                        effect = pivot[rounds,method,'J2']-pivot[rounds,method,'T10']
                        contrasts.append(dict(scope=name,metric=metric,contrast=f'{method} {rounds} J2-T10',**paired_interval(effect)))
    pd.concat(summary,ignore_index=True).to_csv(HERE/'summary.csv',index=False)
    pd.DataFrame(contrasts).to_csv(HERE/'paired.csv',index=False)


if __name__ == '__main__':
    report()
