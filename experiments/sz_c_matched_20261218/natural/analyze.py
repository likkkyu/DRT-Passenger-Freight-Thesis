"""Explore natural overlap in archived Shenzhen runs, without rerunning solvers."""
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
EXPERIMENTS = HERE.parents[1]
SEEDS = ['1234', '4321', '8765']
SAMPLES = [
    ('zero', 'sz_no_lns_20261218', 288, 0),
    ('current', 'sz_confirm_20261218', 288, 50),
    ('prior', 'sz_drl_bridge_20261217/no_idle', 224, 50),
]
BOOTSTRAP_SEED = 26121830
REPLICATES = 20000


def metrics(index, key, job):
    eligible = {str(i) for route in job['buffer'] for i in route if i <= 50}
    assert eligible and len(eligible) == job['after']['completed']
    assert 2 <= len(job['buffer']) <= 9 and all(len(r) >= 8 for r in job['buffer'])
    promises = {}
    responses = []
    for rep in range(16):
        base = index[key, rep, 'B']
        shared = index[key, rep, 'J2']
        assert base['cargo'] == base['accepted'] == base['both'] == 0
        assert shared['reserve'] == 10
        for row in (base, shared):
            assert row['scene'] == job['scene'] and row['requested'] == job['passengers']
            assert row['pax'] == len(eligible) and row['trip'] == len(job['buffer'])
            assert set(row['pax_details']) == eligible
            assert row['cv'] == 0.2 and row['demand'] == len(job['cargo'])
            assert row['paxok'] == sum(z[0] for z in row['pax_details'].values())
            target = {u:z[3] for u,z in row['pax_details'].items()}
            if not promises:
                promises = target
            assert promises == target
        assert 0 <= shared['both'] <= shared['cargo'] <= shared['accepted'] <= shared['demand']
        assert shared['loss'] == sum(base['pax_details'][u][0]*(1-shared['pax_details'][u][0]) for u in eligible)
        detour = shared['km'] - base['km']
        cash = 8*shared['cargo'] - detour - 13.4*(shared['overtime'] - base['overtime'])
        cash_time = cash - 10*(shared['duration'] - base['duration'])/60
        assert abs(cash - shared['money']) < 1e-7 and abs(cash_time - shared['money10']) < 1e-7
        responses.append(dict(
            both=shared['both'], accepted=shared['accepted'], shared=shared['shared'],
            j2_pct=100*shared['paxok']/job['passengers'], pure_pct=100*base['paxok']/job['passengers'],
            drop_pp=100*(base['paxok']-shared['paxok'])/job['passengers'],
            loss100=100*shared['loss'], detour_km=detour, cash=cash, cash_time=cash_time,
            pure_km=base['km'], total_km=shared['km'], duration_min=shared['duration'],
            overtime=shared['overtime'], trips=shared['trip'], confirmed=len(eligible),
        ))
    return pd.DataFrame(responses).mean().to_dict(), promises


def extract(tag, folder, first, steps):
    src = EXPERIMENTS / folder
    manifest = src / 'archive.sha256' if tag!='prior' else src.parent / 'artifacts.sha256'
    hashes = {line.split(maxsplit=1)[1]: line.split(maxsplit=1)[0] for line in manifest.read_text().splitlines()}

    def checked(path):
        content = path.read_bytes()
        assert hashlib.sha256(content).hexdigest() == hashes[str(path.relative_to(manifest.parent))]
        return content

    for scene in range(first, first+64):
        jobs = json.loads(checked(src / 'plans' / f'{scene}.json'))
        rows = json.loads(gzip.decompress(checked(src / 'results' / f'{scene}.gz')))
        index = {(r['key'],r['rep'],r['policy']):r for r in rows}
        assert set(jobs) == set(SEEDS + ['I'])
        assert len(index) == len(rows) == (48 if tag=='prior' else 80)*sum(not job['bad'] for job in jobs.values())
        valid = {}
        for key, job in jobs.items():
            assert job['scene']==scene and job['steps']==steps and job['key']==key
            assert job['cargo']==jobs['I']['cargo'] and job['passengers']==50-len(jobs['I']['cargo'])
            if not job['bad']:
                valid[key] = metrics(index, key, job)
        for seed in SEEDS:
            pair = dict(sample=tag,steps=steps,scene=scene,seed=seed,valid=seed in valid and 'I' in valid,
                        same_riders=False,same_trips=False,exact=False)
            if pair['valid']:
                neural, times_d = valid[seed]
                insert, times_i = valid['I']
                pair.update(same_riders=times_d.keys()==times_i.keys(),same_trips=neural['trips']==insert['trips'])
                if pair['same_riders'] and pair['same_trips']:
                    shifts = np.array([times_d[u]-times_i[u] for u in times_d])
                    pair.update(exact=True, identical_promises=bool((abs(shifts)<1e-7).all()),
                                mean_abs_shift=float(abs(shifts).mean()),mean_signed_shift=float(shifts.mean()))
                    pair.update({'D_'+k:v for k,v in neural.items()})
                    pair.update({'I_'+k:v for k,v in insert.items()})
            yield pair


def summarize(pairs):
    metrics = [col[2:] for col in pairs if col.startswith('D_')]
    for tag, frame in pairs.groupby('sample', sort=False):
        sub = frame.loc[frame.exact]
        for choice in ['all_seeds','available'] + SEEDS:
            if choice=='all_seeds':
                case = sub[sub.all_seeds]
            elif choice=='available':
                case = sub
            else:
                case = sub[sub.seed==choice]
            if case.empty:
                continue
            # Every scene receives equal weight. The insertion baseline occurs once per scene.
            group = case.groupby('scene').mean(numeric_only=True)
            n = len(group)
            indices=np.random.default_rng(BOOTSTRAP_SEED).integers(0, n, size=(REPLICATES,n))
            for metric in metrics:
                d=group['D_'+metric].to_numpy()
                i=group['I_'+metric].to_numpy()
                delta=d-i
                low,high = np.quantile(delta[indices].mean(axis=1),[.025,.975]) if n>=10 else (None,None)
                yield dict(sample=tag,scope=choice,scenes=n,pairs=len(case),metric=metric,
                           neural=d.mean(),insertion=i.mean(),difference=delta.mean(),lo95=low,hi95=high,
                           positive=int((delta>1e-8).sum()),zero=int((abs(delta)<=1e-8).sum()),
                           negative=int((delta< -1e-8).sum()))


def main():
    pairs=pd.DataFrame([x for source in SAMPLES for x in extract(*source)])
    assert len(pairs)==576
    pairs['all_seeds']=pairs.groupby(['sample','scene']).exact.transform('all')
    archived=pd.read_csv(EXPERIMENTS/'sz_no_lns_20261218/plan_matches.csv',dtype={'key':str})
    original={(z.scene,z.key,z.rounds):(z.same_riders,z.same_trips) for z in archived.itertuples()}
    recent={(z.scene,z.seed,z.steps):(z.same_riders,z.same_trips) for z in pairs.itertuples()
            if z.sample!='prior' and z.valid}
    assert recent==original
    pairs.to_csv(HERE/'pair_audit.csv',index=False)
    result = pd.DataFrame(summarize(pairs))
    result.to_csv(HERE/'contrasts.csv',index=False)
    selected=result[result.metric.isin(['both','pure_pct','j2_pct','loss100','cash','cash_time','detour_km'])]
    print(selected[selected.scope.isin(['available','all_seeds'])].round(4).to_string(index=False))
    print(result[result.metric=='both'].round(4).to_string(index=False))
    series=pairs[pairs.exact].groupby(['sample','scene'])[['mean_abs_shift','mean_signed_shift']].mean()
    print(series.groupby('sample').mean())
    print(pairs[pairs.exact].groupby('sample').identical_promises.sum())


if __name__=='__main__':
    main()
