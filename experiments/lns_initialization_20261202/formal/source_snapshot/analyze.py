"""Analyse paired initialization and repeated-search outcomes without pseudoreplication."""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    args=parser.parse_args()
    root=args.directory
    protocol=json.loads((root/'protocol.json').read_text())
    status=json.loads((root/'status.json').read_text())
    assert status['status']=='complete' and status['cases']==32 and status['runs']==384
    cases=[json.loads(p.read_text()) for p in sorted(root.glob('instance_*.json'))]
    assert [c['instance'] for c in cases]==list(range(32))
    labels=protocol['initializers']
    seeds=protocol['search_seeds']
    expected={(label,seed) for label in labels for seed in seeds}
    summary=[]
    case_values={}
    trace_rows=[]
    audits=0
    for case in cases:
        assert {(r['initializer'],r['search_seed']) for r in case['runs']}==expected
        assert len(case['runs'])==len(expected)
        for run in case['runs']:
            assert not run['audit']['violations'] and not run['audit']['unfulfilled']
            assert run['final_cost']['completed']==run['audit']['completed']
            assert run['final_cost']['objective']<=run['initial_cost']['objective']+1e-8
            assert all(a['seconds']<=b['seconds'] for a,b in zip(run['history'],run['history'][1:]))
            audits+=1
        for group in ['neural','insertion']:
            selected=[r for r in case['runs'] if (r['initializer']=='insertion')==(group=='insertion')]
            for stage in ['initial','final']:
                for metric in ['completed','objective','distance','vehicles']:
                    value=np.mean([r[stage+'_cost'][metric] for r in selected])
                    case_values.setdefault((group,stage,metric),[]).append(float(value))
            for milestone in [0,.1,.25]:
                snapshots=[max((h for h in r['history'] if h['seconds']<=milestone),key=lambda h:h['seconds']) for r in selected]
                trace_rows.append(dict(instance=case['instance'],group=group,milestone=str(milestone),
                                       service_rate=2*np.mean([h['completed'] for h in snapshots]),
                                       objective=np.mean([h['objective'] for h in snapshots])))
            trace_rows.append(dict(instance=case['instance'],group=group,milestone='return',
                                   service_rate=2*np.mean([r['final_cost']['completed'] for r in selected]),
                                   objective=np.mean([r['final_cost']['objective'] for r in selected])))
    indices=np.random.default_rng(6120222).integers(0,32,size=(100000,32))
    def estimate(values):
        values=np.asarray(values)
        distribution=values[indices].mean(axis=1)
        return dict(mean=float(values.mean()),ci95=np.quantile(distribution,[.025,.975]).tolist())
    for group in ['neural','insertion']:
        for stage in ['initial','final']:
            for metric in ['completed','objective','distance','vehicles']:
                v=np.array(case_values[group,stage,metric])
                if metric=='completed':v*=2
                summary.append(dict(group=group,stage=stage,metric='service_percent' if metric=='completed' else metric,
                                    **estimate(v)))
    contrasts={}
    for metric in ['completed','objective']:
        final_n=np.array(case_values['neural','final',metric])
        final_i=np.array(case_values['insertion','final',metric])
        if metric=='completed':final_n*=2;final_i*=2
        difference=final_n-final_i
        contrasts[metric]=dict(**estimate(difference),
            positive_tied_negative=[int(sum(difference>1e-8)),int(sum(abs(difference)<=1e-8)),int(sum(difference< -1e-8))])
    for group in ['neural','insertion']:
        gains=2*(np.array(case_values[group,'final','completed'])-np.array(case_values[group,'initial','completed']))
        contrasts[group+'_gain_pp']=estimate(gains)
    runs=[r for c in cases for r in c['runs']]
    result=dict(cases=32,search_runs=384,final_audits_passed=audits,
                primary='neural minus insertion final service pp',summary=summary,contrasts=contrasts,
                actual_search_seconds=dict(mean=float(np.mean([r['search_seconds'] for r in runs])),
                                           maximum=float(max(r['search_seconds'] for r in runs))),
                mean_iterations={g:float(np.mean([r['iterations'] for r in runs if (r['initializer']=='insertion')==(g=='insertion')])) for g in ['neural','insertion']},
                bootstrap_draws=100000,bootstrap_seed=6120222,
                scope='fixed starts and three fixed search seeds averaged within paired case; search-only timing')
    (root/'analysis.json').write_text(json.dumps(result,indent=2))
    with (root/'anytime.csv').open('w',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=list(trace_rows[0]));writer.writeheader();writer.writerows(trace_rows)
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout='constrained')
    for group,color,marker in [('neural','#276C73','o'),('insertion','#576B85','s')]:
        points=[]
        for milestone in ['0','0.1','0.25','return']:
            group_rows=[r for r in trace_rows if r['group']==group and r['milestone']==milestone]
            assert len(group_rows)==32
            points.append(estimate([r['service_rate'] for r in group_rows]))
        means=np.array([v['mean'] for v in points])
        intervals=np.array([v['ci95'] for v in points])
        axes[0].errorbar(range(4),means,yerr=np.stack([means-intervals[:,0],intervals[:,1]-means]),label=group,color=color,marker=marker,capsize=3)
        vals=np.array(case_values[group,'final','completed'])*2
        initial=np.array(case_values[group,'initial','completed'])*2
        axes[1].scatter(initial,vals,label=group,color=color,marker=marker,alpha=.65)
    axes[0].set_xticks(range(4),['Initial','0.10 s','0.25 s','Return (~0.50 s)'])
    axes[0].set_ylabel('Completed orders (%)');axes[0].set_ylim(85,101)
    axes[0].legend();axes[1].plot([85,100],[85,100],'--',color='.7')
    axes[1].set_xlabel('Initial service (%)');axes[1].set_ylabel('Final service (%)')
    for ax in axes:ax.grid(alpha=.2);ax.spines[['top','right']].set_visible(False)
    fig.savefig(root/'initialization_anytime.png',dpi=220);fig.savefig(root/'initialization_anytime.pdf');plt.close(fig)
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in root.glob('instance_*.json')}
    (root/'verification.json').write_text(json.dumps(dict(status='PASS',raw_cases=32,runs=384,
        independent_audits=audits,objective_nonworsening=True,result_sha256=hashes),indent=2))
    print(json.dumps(result,indent=2))
if __name__=='__main__':
    main()
