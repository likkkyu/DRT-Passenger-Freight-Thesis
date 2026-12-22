"""Paired original versus strengthened MILP. Same initial route, budget, and seed."""
from pathlib import Path
import os,sys,gzip,json,time,math,resource
here=Path(__file__).resolve().parent
root=Path.cwd().resolve()
sys.path[:0]=[str(root/"scip_1221/libs"),str(root/'experiments/wtc_shared_decoder_20261221')]
from experiment import read,write,sha,stamp,digest,config,pilot,tensors,seeds,reset,decode,replay
from scip_selective import SelectiveSCIP,scalar_cost
from strengthened import StrengthenedSCIP,TightenedSCIP,CompactSCIP
import pyscipopt
assert __debug__ and pyscipopt.__version__=='5.4.1'
import traceback
spec=read(here/'plan.json')
E=pyscipopt.SCIP_EVENTTYPE
events=E.BESTSOLFOUND|E.NODEFOCUSED|E.NODESOLVED|E.LPSOLVED|E.PRESOLVEROUND

def extract(engine,m,best,n):
    edges=[e for e,v in engine.x.items() if m.getSolVal(best,v)>.5]
    successor={i:j for i,j in edges if i};routes=[];visited=set()
    for _,first in sorted(e for e in edges if e[0]==0):
        route=[];cur=first
        while cur:
            if cur in visited:raise RuntimeError('Cycle or duplicate in extracted routes')
            visited.add(cur);route.append(cur);cur=successor[cur]
        routes.append(route)
    if len(visited)!=sum(i!=0 for i,j in edges):raise RuntimeError('Disconnected solution')
    rejected=sum(m.getSolVal(best,z)<.5 for z in engine.z.values());actions=[]
    for route in routes:actions.extend(route+[0])
    actions.extend([2*n+1]*rejected)
    return actions

class Track(pyscipopt.Eventhdlr):
    error=None
    def eventinit(self):self.model.catchEvent(events,self)
    def eventexit(self):self.model.dropEvent(events,self)
    def eventexec(self,event):
        try:self.observe(event.getType()==E.BESTSOLFOUND)
        except Exception:
            self.error=traceback.format_exc()
            self.model.interruptSolve()

def solve(n,i,mode,test,variant):
    import decoder as d
    import torch
    assert torch.get_num_threads()==torch.get_num_interop_threads()==1
    assert 'compare' not in sys.modules and 'insert' not in sys.modules
    ref=spec['case_refs'][f'{n}_{i}']
    row=read(here/f'data_{n}.json')[i]
    s=row['sample']
    assert row['scenario']==digest(s)==ref['scenario'] and row['i']==i and row['n']==n
    out=here/('smoke' if test else 'raw')/f'{n}_{i}_{mode}_{variant}.json'
    assert not out.exists()
    cuts=[12,22] if test else spec['cutoffs'][str(n)]
    cap=cuts[-1]
    cfg=config(n);p=cfg['profile'];c=cfg['config'];kw=cfg['kwargs']
    d.ac.Config.set_normalization_profile(n,p)
    assert d.ac.parameters(d.ac.Config)==c and d.ac.profile(n)==p
    assert kw['min_orders_per_dispatch']==4 and kw['max_concurrent_open_orders']==6
    seed,_=seeds(n,i,0,'GA',True)
    trace=[];marks={}
    rec=dict(n=n,i=i,mode=mode,variant=variant,test=test,scenario=row['scenario'],plan=sha(here/'plan.json'),
             started=stamp(),trace=trace,marks=marks,seed=spec['seed'],cap=cap)
    start=time.perf_counter()
    def elapsed():return time.perf_counter()-start
    inp=d.default_collate([tensors(s)])
    if mode=='common':
        order=pilot.initial(n,seed)
        reset(d)
        with torch.no_grad():cost,warm=decode(d,inp,kw,n,order)
        rec.update(init_seed=seed,decode_s=elapsed(),init_sha=digest(order))
        assert digest(order)==ref['init'] and abs(cost-ref['first'][0])<.02
    exact=s.copy()
    for key,k in [('demand_passenger',15),('demand_cargo',20)]:
        exact[key]=[round(x*k)/k for x in s[key]]
        assert max(abs(x-y) for x,y in zip(exact[key],s[key]))<1e-7
    factory = {'original':SelectiveSCIP,'strengthened':StrengthenedSCIP,
               'tightened':TightenedSCIP,'compact':CompactSCIP}[variant]
    engine=factory(c,p,vehicles=(n+5)//6,time_limit=cap,threads=1,seed=spec['seed'],verbose=False,min_completed_per_dispatch=4,feasibility_tolerance=1e-7)
    m=engine.build(exact)
    assert m.getParam('timing/clocktype')==2
    m.setRealParam('limits/memory',float(spec['memory_mb']))
    for actions in ([[2*n+1]*n,warm] if mode=='common' else [[2*n+1]*n]):
        assert engine.add_route_start(actions)
        trace.append(dict(s=elapsed(),actions=actions,obj=float(m.getSolObjVal(m.getBestSol()))))
    if mode=='common':assert abs(trace[-1]['obj']-cost)<.02
    baseline=trace[-1]['obj']
    assert elapsed()<cap
    last=dict(s=trace[-1]['s'],index=len(trace)-1,dual=None,gap=None,nodes=0)
    saved=0
    def save():
        write(out.with_suffix('.live'),dict(rec,last=last,updated=stamp()))
    def mark(t,proof=False):
        for cutoff in cuts:
            if str(cutoff) not in marks and (proof or t>cutoff):
                marks[str(cutoff)]=dict(last,optimal=proof)
    def observe(force=False):
        nonlocal last,saved
        t=elapsed()
        if not force and t-last['s']<.5:return
        before=len(marks)
        mark(t)
        if t>cap:return
        best=m.getBestSol()
        obj=float(m.getSolObjVal(best))
        if obj<trace[-1]['obj']-1e-7:
            trace.append(dict(s=t,actions=extract(engine,m,best,n),obj=obj))
        dual=float(m.getDualbound());gap=float(m.getGap())
        last=dict(s=t,index=len(trace)-1,dual=dual if abs(dual)<1e19 else None,
                  gap=gap if gap<1e19 else None,nodes=m.getNNodes(),clock=m.getSolvingTime())
        if len(marks)>before or t-saved>30:
            save();saved=t
    watcher=Track();watcher.observe=observe
    m.includeEventhdlr(watcher,'track','Record incumbents and last observed bounds')
    rec.update(pre_s=elapsed(),variables=engine.original_variables,constraints=engine.original_constraints,
               version=[m.getMajorVersion(),m.getMinorVersion(),m.getTechVersion()])
    save()
    m.setRealParam('limits/time',max(.001,cap-elapsed()-.02))
    m.optimize()
    end=elapsed()
    assert not watcher.error,watcher.error
    status=str(m.getStatus())
    observe(True)
    assert status in ('optimal','timelimit'),status
    proof=status=='optimal' and end<=cap and last['gap']==0
    mark(cap+1,proof)
    rec.update(status=status,elapsed=end,clock=m.getSolvingTime(),optimal=proof,
               peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    m.freeProb()
    for j,q in enumerate(trace):
        a=q['actions']
        aud=replay(s,a,n,p)
        with torch.no_grad():tensor=d.MCVRPPDTW.get_costs(inp,torch.tensor([a],dtype=torch.long))[0].item()
        assert abs(aud['objective']-q['obj'])<.02 and abs(tensor-aud['objective'])<.02
        if mode=='common' and j==1:assert [aud['total'],aud['plan_sha'][:20]]==ref['first'][1:]
        q.update(audit=aud,tensor=tensor)
    rec.update(first_service=next((q['s'] for q in trace if q['audit']['total']),None),
               improved_s=next((q['s'] for q in trace if q['obj']<baseline-1e-5),None),ended=stamp())
    assert all(x['s']<=int(k) and trace[x['index']]['s']<=x['s'] for k,x in marks.items())
    assert 'clock' in last
    write(out,rec)
    print(out.name,status,end,len(trace),last,flush=True)

if __name__=='__main__':
    n,i=map(int,sys.argv[1:3])
    assert n in (25,50) and 0<=i<4 and sys.argv[3] in spec['methods'] and sys.argv[4] in ('smoke','run')
    assert sys.argv[5] in spec['variants']
    solve(n,i,sys.argv[3],sys.argv[4]=='smoke',sys.argv[5])
