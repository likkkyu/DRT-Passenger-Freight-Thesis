"""Count matched decision paths, paired gains and cost contributions from the separate audit."""
import csv
from statistics import mean
from gap_check import OUT, table
from protocol import write, read, sha, HERE


def load(name):
    with (OUT/name).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def main():
    masks=load('mask_replay_25.csv')
    cohort={(int(x['i']),x['method']):x for x in masks if x['r']=='0'}
    assert len(cohort)==400
    cap={x['plan']:x['status'] for x in load('cap_sensitivity_25.csv')}
    assert set(cap)=={x['plan'] for x in cohort.values() if x['status']=='uncertified'}
    audited=load('audit_25.csv')
    ref={int(x['i']):int(x['total']) for x in audited if x['method']=='DRL'}
    cases=[]
    for i in range(200):
        pair=[cohort[i,m] for m in ('GA','SA')]
        assert all(x['plan']==next(z['plan_sha'] for z in audited
                   if z['i']==str(i) and z['method']==x['method'] and z['r']=='0') for x in pair)
        passed=[int(x['served']) for x in pair if x['status']=='pass']
        cases.append(dict(i=i,drl=ref[i],ga_r0=pair[0]['status'],sa_r0=pair[1]['status'],
             reachable_full=int(25 in passed),reachable_more=int(any(v>ref[i] for v in passed))))
    table('mask_cases_25.csv',cases)
    subset=[x for x in cases if x['drl']<25]
    print('DRL incomplete, full witness, improvement witness:',len(subset),
          sum(x['reachable_full'] for x in subset),sum(x['reachable_more'] for x in subset))
    for n in (25,50):
        if not (OUT/f'check_{n}.json').is_file():
            continue
        audit=load(f'audit_{n}.csv')
        info=read(OUT/f'check_{n}.json')
        assert info['check_sha']==sha(HERE/'gap_check.py')
        methods=['DRL','Initial','GA','SA','DRL_order_insert']
        rows={m:[x for x in audit if x['method']==m] for m in methods}
        gains=[]
        for i in range(200):
            group={m:[x for x in v if int(x['i'])==i] for m,v in rows.items()}
            assert all(len(group[m])==(5 if m in ('GA','SA') else 1) for m in group)
            done={m:mean(int(x['total']) for x in v) for m,v in group.items()}
            gains.append(dict(i=i,**done,initial_gain=done['Initial']-done['DRL'],
                ga_gain=done['GA']-done['Initial'],sa_gain=done['SA']-done['Initial']))
        table(f'decomposition_{n}.csv',gains)
        out=[]
        for m,v in rows.items():
            a=info['metrics'][m]
            other=[float(x['objective'])-575*int(x['unserved']) for x in v]
            out.append(dict(method=m,service_pct=a['pct'],on_time_pct=100*a['ontime']/n,
                      passenger_pct=100*sum(int(x['passenger']) for x in v)/sum(int(x['pn']) for x in v),
                      cargo_pct=100*sum(int(x['cargo']) for x in v)/sum(int(x['cn']) for x in v),
                      avg_objective=a['objective'],avg_rejection=575*(n-a['total']),
                      avg_other=mean(other),max_other=max(other),mean_trips=a['trips'],mean_km=a['km'],
                      min_time_margin_s=min(float(x['margin_secs']) for x in v)))
        table(f'metrics_{n}.csv',out)
        for field in ('initial_gain','ga_gain','sa_gain'):
            print(n,field,'mean, improved, unchanged, worse',mean(r[field] for r in gains),
               *(sum(op(r[field]) for r in gains) for op in (lambda x:x>0,lambda x:x==0,lambda x:x<0)))


if __name__=='__main__':
    main()
