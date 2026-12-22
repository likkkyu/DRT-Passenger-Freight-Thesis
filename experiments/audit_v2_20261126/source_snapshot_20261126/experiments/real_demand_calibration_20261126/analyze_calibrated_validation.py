"""Recompute paired conditional results and verify full archive completeness."""
import hashlib,json,math,sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];sys.path.insert(0,str(ROOT/'thesis_research_20261107'))
from analyze_dynamic_insertion_metrics import reconstruct

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())

def verify(path,n):
    plan=read(path/'protocol.json');assert not plan['pilot'] and read(path/'status.json')=={'status':'completed','cases':n};assert set(p.name for p in path.glob('instance_*.json'))=={f'instance_{i:03d}.json' for i in range(n)};assert all(sha(ROOT/f)==h for f,h in plan['source_sha256'].items());return plan,[read(path/f'instance_{i:03d}.json') for i in range(n)]

def main():
    m=read(HERE/'formal_cases/manifest.json');n=m['n'];assert n==32 and not m['pilot'] and min(m['base_indices'])>=2 and len(set(m['base_indices']))==32
    assert m['case_sha256']==sha(HERE/'formal_cases/cases.pt')
    ps,stat=verify(HERE/'formal_static',n);pd,dyn=verify(HERE/'formal_dynamic',n);assert ps['cases_sha256']==pd['input_sha256']==m['case_sha256']
    rng=np.random.default_rng(20261126);boot=rng.integers(0,n,size=(20000,n));summary={'scope':'paired simulated scenarios conditional on one technical GPS sample; no population or field-demand inference','status':'passed','n':n,'static':{},'dynamic':{}}
    def effect(a,b):
        d=np.asarray(a)-np.asarray(b);return {'left':float(np.mean(a)),'right':float(np.mean(b)),'delta':float(np.mean(d)),'ci95':np.quantile(d[boot].mean(1),[.025,.975]).tolist(),'win_tie_loss':[int((d>1e-8).sum()),int((abs(d)<=1e-8).sum()),int((d<-1e-8).sum())]}
    labels=['insertion',*ps['static_model_hashes']];raw={};final={};audit_n=0
    for label in labels:
        rr=[r['static'][label] for r in stat];assert all(r['raw_audit']['valid'] and r['raw_audit']['completed']==r['raw_cost']['completed'] and math.isfinite(r['raw_seconds']) for r in rr)
        audit_n+=n
        for r in rr:
            if r['available']:
                assert r['final_audit']['valid'] and r['final_audit']['completed']==r['final_cost']['completed'] and r['chosen_seconds']<=ps['static_total_seconds'] and r['final_cost']['objective']<=r['raw_cost']['objective']+1e-8;audit_n+=1
            else:assert r['raw_seconds']>ps['static_total_seconds'] and 'final_audit' not in r
        raw[label]=np.array([r['raw_audit']['completed']*2 if r['raw_seconds']<=ps['static_total_seconds'] else 0 for r in rr]);final[label]=np.array([r['final_audit']['completed']*2 if r['available'] else 0 for r in rr]);available=[r for r in rr if r['available']]
        summary['static'][label]={'raw_to_final_coverage':effect(final[label],raw[label]),'available':len(available),'mean_raw_seconds':float(np.mean([r['raw_seconds'] for r in rr])),'mean_final_objective_conditional':float(np.mean([r['final_cost']['objective'] for r in available])) if available else None,'mean_iterations':float(np.mean([r['iterations'] for r in rr]))}
    a=np.mean([final[k] for k in labels[1:]],axis=0);b=np.mean([raw[k] for k in labels[1:]],axis=0);summary['static']['neural_fixed_model_average']={'lns_gain':effect(a,b),'versus_insertion':effect(a,final['insertion'])};summary['static']['verified_audit_records']=audit_n
    vals={k:[] for k in ('D0','D1-SP','D2-MP')}
    for row in dyn:
        ref=row['methods']['D0']
        for k,r in row['methods'].items():
            assert r['releases']==ref['releases'] and r['answer_deadlines']==ref['answer_deadlines'];metrics,_=reconstruct(r);assert metrics['dynamic_completed']==r['dynamic_completed'];vals[k].append({'completed':r['completed'],'trips':r['trips'],'dynamic_completed':metrics['dynamic_completed'],'active_trip_insertions':metrics['active_trip_insertions'],'max_decision_seconds':metrics['max_decision_seconds']})
    for k,v in vals.items():summary['dynamic'][k]={metric:float(np.max([r[metric] for r in v]) if metric=='max_decision_seconds' else np.mean([r[metric] for r in v])) for metric in v[0]}
    for a,b in [('D1-SP','D0'),('D2-MP','D1-SP')]:summary['dynamic'][f'{a} minus {b}']={metric:effect([r[metric] for r in vals[a]],[r[metric] for r in vals[b]]) for metric in ('completed','dynamic_completed','active_trip_insertions','trips')}
    summary['dynamic']['verified_event_trajectories']=3*n
    (HERE/'formal_analysis.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n');print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
