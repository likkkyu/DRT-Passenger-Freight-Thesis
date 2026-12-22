"""Read-only recheck of returned SCIP runs against fixed data and available GA/SA starts."""
from pathlib import Path
import sys,statistics,csv
home=Path(__file__).resolve().parent
sys.path.insert(0,str(home.parent/'wtc_shared_decoder_20261221'))
from experiment import ROOT,DEST,CAL,SIZES,config,read,write,sha,dataset,replay,verify_inputs,digest,seeds,pilot
from formal_worker import order
from budget import validate,pair
from formal_report import detail
base=ROOT/'outputs'/home.name
remote=Path(sys.argv[1]).resolve()
cloud=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else ROOT/'outputs/wtc_autodl_20261221/remote'
spec=read(base/'spec.json')
plan=read(remote/'manifest.json')
assert sha(home/'solve_one.py')==plan['code'] and sha(home/'supervise.py')==plan['launcher']
assert sha(base/'spec.json')==plan['spec_hash']
assert sha(DEST/'manifest.json')==spec['batch']==plan['batch']
assert verify_inputs()==spec['inputs']
def dump(p,rows):
    if not rows:return
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
out=base/('audit_'+remote.name)
out.mkdir(exist_ok=True)
log=[];matches=[];summary=[]
for n in SIZES:
    data=dataset(n)
    profile=config(n)['profile']
    cap=spec['budgets'][str(n)]
    other=DEST if n<=50 else cloud
    for path in [remote/f'test/{n}/000.json']+sorted((remote/'raw'/str(n)).glob('*.json')):
        rec=read(path);i=rec['i'];test=rec['test']
        assert path==remote/('test' if test else 'raw')/str(n)/f'{i:03d}.json'
        assert 0<=i<100 and rec['n']==n and rec['cap_s']==cap
        assert rec['spec_hash']==plan['spec_hash'] and rec['code_hash']==plan['code']
        row=read(CAL/f'data_{n}.json')[i] if test else data[i]
        assert rec['scenario']==row['scenario']
        seed=seeds(n,i,0,'GA',test)[0]
        assert rec['init_seed']==seed and digest(pilot.initial(n,seed))==rec['init_sha']
        initial=replay(row['sample'],rec['initial_actions'],n,profile)
        chosen=replay(row['sample'],rec['actions'],n,profile)
        assert initial==rec['initial'] and chosen==rec['audit']
        milp=rec['solver']
        assert milp['threads']==1 and milp['seed']==1234 and milp['min_completed_per_dispatch']==4
        assert milp['warm_start_added'] and abs(chosen['objective']-rec['tensor'])<.02
        assert abs(replay(row['sample'],milp['actions'],n,profile)['objective']-milp['objective'])<.02
        assert rec['initial_s']<cap and (rec['late'] or rec['pre_solve_s']+max(0,rec['found_s'])<=cap)
        assert rec['optimal']==(milp['status']=='optimal' and not rec['late'])
        entry=dict(n=n,i=i,test=test,served=chosen['total'],initial=initial['total'],objective=chosen['objective'],
                    improved=rec['improved'],status=milp['status'],optimal=rec['optimal'],gap=rec['gap'],
                    primal=milp['primal_bound'],dual=milp['dual_bound'],late=rec['late'],wall=rec['elapsed_s'],
                    initial_s=rec['initial_s'],build_s=milp['build_seconds'],solver_s=rec['solver_clock_s'],peak_gib=rec['peak_gib'])
        log.append(entry)
        if test or not (other/'manifest.json').exists():continue
        batch=sha(other/'manifest.json')
        if n>=100:assert read(other/'manifest.json')['mac_id']==spec['batch']
        paired={};served={m:[] for m in ('GA','SA','DRL')}
        for m,r in order(n,i):
            src=other/'raw'/str(n)/f'{i:03d}_{m}_{r}.json'
            if not src.exists():continue
            ref=read(src)
            validate(row,ref,m,r,cap,batch,False,profile)
            if r==0 and m!='DRL':
                assert ref['init_sha']==rec['init_sha'] and ref['trace'][0][3]==initial['plan_sha'][:20]
            paired[m,r]=ref
            served[m].append(detail(row,ref)['total'])
        if len(paired)==11:
            for r in range(5):pair(paired['GA',r],paired['SA',r])
            matches.append(dict(n=n,i=i,SCIP=100*chosen['total']/n,
                                **{m:100*statistics.mean(v)/n for m,v in served.items()}))
    for cohort,k in [('original',min(n if n>50 else 30,100)),('paired100',100)]:
        pool=[a for a in matches if a['n']==n and a['i']<k]
        summary.append(dict(n=n,cohort=cohort,required=k,paired=len(pool),
                 **{m:statistics.mean(x[m] for x in pool) if len(pool)==k else None for m in ('GA','SA','SCIP','DRL')}))
dump(out/'checked.csv',log);dump(out/'matched.csv',matches);dump(out/'summary.csv',summary)
print('verified',len(log),'formal',sum(not x['test'] for x in log),'paired',len(matches))
