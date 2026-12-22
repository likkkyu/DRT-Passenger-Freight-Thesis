"""Fixed-cost physical MILP. One charged paired initial permutation. No insertion."""
from pathlib import Path
import os,sys,gzip,json,time,math,resource
here=Path(__file__).resolve().parent
root=Path.cwd().resolve()
sys.path[:0]=[str(here/'libs'),str(root/'experiments/wtc_shared_decoder_20261221')]
from experiment import read,write,sha,stamp,digest,config,pilot,tensors,seeds,reset,decode,replay
from scip_selective import SelectiveSCIP,scalar_cost
import pyscipopt
assert __debug__ and pyscipopt.__version__=='5.4.1'
spec=read(here/'spec.json')
class Limited(SelectiveSCIP):
    def add_route_start(self,actions):
        ok=super().add_route_start(actions)
        assert ok
        m=self.model
        assert m.getParam('timing/clocktype')==2
        m.setRealParam('limits/memory',float({25:1800,50:2800,100:6000,200:13500}[self.n]))
        self.pre=time.perf_counter()-self.start
        self.remaining=max(.001,self.cap-self.pre-.02)
        self.time_limit=min(self.remaining,8.) if self.test else self.remaining
        m.setRealParam('limits/time',self.time_limit)
        return ok

def solve(n,i,test):
    import decoder as d
    import torch
    assert torch.get_num_threads()==torch.get_num_interop_threads()==1
    assert 'compare' not in sys.modules and 'insert' not in sys.modules
    file=here/f's{n}.gz'
    assert spec['files'][file.name]==sha(file)
    with gzip.open(file,'rt') as f:groups=json.load(f)
    row=groups['dev'] if test else groups['formal'][i]
    s=row['sample']
    assert row['scenario']==digest(s) and row['i']==i and row['n']==n
    cfg=config(n);p=cfg['profile'];c=cfg['config'];kw=cfg['kwargs']
    d.ac.Config.set_normalization_profile(n,p)
    assert d.ac.parameters(d.ac.Config)==c and d.ac.profile(n)==p
    assert kw['min_orders_per_dispatch']==4 and kw['max_concurrent_open_orders']==6
    cap=spec['budgets'][str(n)]
    seed,_=seeds(n,i,0,'GA',test)
    started=stamp()
    start=time.perf_counter()
    inp=d.default_collate([tensors(s)])
    order=pilot.initial(n,seed)
    reset(d)
    with torch.no_grad():cost,warm=decode(d,inp,kw,n,order)
    init_s=time.perf_counter()-start
    assert init_s<cap
    exact=s.copy()
    for key,k in [('demand_passenger',15),('demand_cargo',20)]:
        exact[key]=[round(x*k)/k for x in s[key]]
        assert max(abs(x-y) for x,y in zip(exact[key],s[key]))<1e-7
    engine=Limited(c,p,vehicles=(n+5)//6,time_limit=cap,threads=1,seed=spec['seed'],verbose=False,min_completed_per_dispatch=4,feasibility_tolerance=1e-7)
    engine.start=start;engine.cap=cap;engine.test=test
    result=engine.solve(exact,warm_actions=warm)
    elapsed=time.perf_counter()-start
    m=engine.model
    found=m.getSolTime(m.getBestSol())
    clock=m.getSolvingTime()
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(2**(20 if sys.platform=='linux' else 30))
    assert result['status'] in ('optimal','timelimit','memlimit','gaplimit')
    assert result['warm_start_added'] and result['threads']==1
    init=replay(s,warm,n,p)
    assert abs(init['objective']-cost)<.02
    if test:
        ref=spec['checks'][str(n)]
        assert digest(order)==ref['init'] and abs(cost-ref['first'][0])<.02
        assert [init['total'],init['plan_sha'][:20]]==ref['first'][1:]
    act=result['actions']
    aud=replay(s,act,n,p)
    assert abs(aud['objective']-result['objective'])<.02 and aud['total']==result['completed']
    assert aud['objective']<=init['objective']+.02
    late=engine.pre+max(0,found)>cap or engine.pre>cap
    selected=warm if late else act
    chosen=init if late else aud
    with torch.no_grad():tensor=d.MCVRPPDTW.get_costs(inp,torch.tensor([selected],dtype=torch.long))[0].item()
    assert abs(tensor-chosen['objective'])<.02
    m.freeProb()
    gap=result['gap']
    valid=not late and gap is not None and math.isfinite(gap) and gap<1e19
    rec=dict(method='SCIP',n=n,i=i,test=test,scenario=row['scenario'],origin='autodl',started=started,ended=stamp(),
             cap_s=cap,elapsed_s=elapsed,init_seed=seed,init_sha=digest(order),initial_actions=warm,initial=init,
             initial_s=init_s,pre_solve_s=engine.pre,solver_clock_s=clock,found_s=found,late=late,peak_gib=peak,
             actions=selected,audit=chosen,tensor=tensor,solver=result,improved=chosen['objective']<init['objective']-1e-5,
             gap=gap if valid else None,optimal=result['status']=='optimal' and not late,
             spec_hash=sha(here/'spec.json'),code_hash=sha(Path(__file__)))
    folder=here/('test' if test else 'raw')/str(n)
    file=folder/f'{i:03d}.json'
    assert not file.exists()
    write(file,rec)
    print(stamp(),n,i,result['status'],chosen['total'],round(elapsed,3),round(peak,3),rec['gap'],flush=True)

if __name__=='__main__':
    n,i=map(int,sys.argv[1:3])
    assert n in (25,50,100,200) and 0<=i<100 and sys.argv[3] in ('test','formal')
    solve(n,i,sys.argv[3]=='test')
