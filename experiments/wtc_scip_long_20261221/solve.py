"""One SCIP solver-clock limited run, on an immutable scenario and common initial rank."""
from pathlib import Path
import math
import os
import resource
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
ROOT=Path.cwd().resolve()
sys.path[:0]=[str(ROOT/'scip_1221/libs'),str(ROOT/'experiments/wtc_shared_decoder_20261221')]
from experiment import read,write,sha,stamp,digest,config,pilot,tensors,seeds,reset,decode,replay
from strengthened import CompactSCIP
from scip_selective import scalar_cost
import pyscipopt as scip
assert __debug__ and scip.__version__=='5.4.1'
PLAN=read(HERE/'plan.json')

def extract(engine,model,best,n):
    edges=[e for e,v in engine.x.items() if model.getSolVal(best,v)>.5]
    successor={i:j for i,j in edges if i}
    actions=[]
    visited=set()
    for _,first in sorted(e for e in edges if e[0]==0):
        cur=first
        while cur:
            if cur in visited:
                raise RuntimeError('Cycle or duplicate visit')
            visited.add(cur)
            actions.append(cur)
            cur=successor[cur]
        actions.append(0)
    assert len(visited)==sum(i!=0 for i,j in edges)
    rejected=sum(model.getSolVal(best,z)<.5 for z in engine.z.values())
    actions.extend([2*n+1]*rejected)
    return actions

class Observer(scip.Eventhdlr):
    events=scip.SCIP_EVENTTYPE.BESTSOLFOUND|scip.SCIP_EVENTTYPE.NODEFOCUSED|scip.SCIP_EVENTTYPE.NODESOLVED|scip.SCIP_EVENTTYPE.LPSOLVED|scip.SCIP_EVENTTYPE.PRESOLVEROUND
    error=None
    def eventinit(self):
        self.model.catchEvent(self.events,self)
    def eventexit(self):
        self.model.dropEvent(self.events,self)
    def eventexec(self,event):
        try:
            self.observe(event.getType()==scip.SCIP_EVENTTYPE.BESTSOLFOUND)
        except Exception:
            self.error=traceback.format_exc()
            self.model.interruptSolve()

def solve(n,i,phase):
    import decoder as d
    import torch
    assert torch.get_num_threads()==torch.get_num_interop_threads()==1
    assert 'compare' not in sys.modules and 'insert' not in sys.modules
    development=phase=='development'
    datafile=HERE/f'data_{n}.json'
    assert sha(datafile)==PLAN['files'][datafile.name]
    row=read(datafile)[phase][i]
    assert row['scenario']==digest(row['sample']) and row['i']==i and row['n']==n
    source=row['sample']
    cap=PLAN['solver_seconds']
    cuts=PLAN['cutoffs']
    cfg=config(n);p=cfg['profile'];c=cfg['config'];kw=cfg['kwargs']
    d.ac.Config.set_normalization_profile(n,p)
    assert d.ac.parameters(d.ac.Config)==c and d.ac.profile(n)==p
    assert kw['min_orders_per_dispatch']==4 and kw['max_concurrent_open_orders']==6
    seed,_=seeds(n,i,0,'GA',development)
    out=HERE/phase/f'{n}_{i:03d}.json'
    assert not out.exists()
    trace=[]
    marks={}
    rec=dict(n=n,i=i,phase=phase,variant='compact',scenario=row['scenario'],plan=sha(HERE/'plan.json'),
             cap_s=cap,trace=trace,marks=marks,threads=1,seed=PLAN['seed'],started=stamp())
    wall=time.perf_counter()
    inp=d.default_collate([tensors(source)])
    order=pilot.initial(n,seed)
    reset(d)
    with torch.no_grad():
        cost,warm=decode(d,inp,kw,n,order)
    rec.update(init_seed=seed,init_sha=digest(order),decode_s=time.perf_counter()-wall)
    init=replay(source,warm,n,p)
    assert abs(init['objective']-cost)<.02
    if development:
        ref=PLAN['case_refs'][str(n)]
        assert ref['scenario']==row['scenario'] and ref['init']==digest(order)
        assert abs(ref['first'][0]-cost)<.02
        assert [init['total'],init['plan_sha'][:20]]==ref['first'][1:]
    exact=source.copy()
    for key,k in [('demand_passenger',15),('demand_cargo',20)]:
        exact[key]=[round(x*k)/k for x in source[key]]
        assert max(abs(x-y) for x,y in zip(exact[key],source[key]))<1e-7
    engine=CompactSCIP(c,p,vehicles=(n+5)//6,threads=1,time_limit=cap,seed=PLAN['seed'],
                       verbose=False,min_completed_per_dispatch=4,feasibility_tolerance=1e-7)
    model=engine.build(exact)
    assert model.getParam('timing/clocktype')==2
    model.setRealParam('limits/memory',float(PLAN['memory_mb'][str(n)]))
    # Initial route and fallback exist before the solver clock starts.
    for index,actions in enumerate(([2*n+1]*n,warm)):
        accepted=engine.add_route_start(actions)
        assert accepted or (index==1 and init['total']==0)
        trace.append(dict(s=0.,actions=actions,obj=float(model.getSolObjVal(model.getBestSol()))))
    assert abs(trace[-1]['obj']-cost)<.02
    baseline=trace[-1]['obj']
    last=dict(s=0.,index=len(trace)-1,dual=None,gap=None,nodes=0)
    saved=-30.
    def save():
        write(out.with_suffix('.live'),dict(rec,last=last,updated=stamp(),wall_s=time.perf_counter()-wall))
    def mark(t,proof=False):
        for cutoff in cuts:
            if str(cutoff) not in marks and (proof or t>cutoff):
                marks[str(cutoff)]=dict(last,optimal=proof)
    def observe(force=False):
        nonlocal last,saved
        t=model.getSolvingTime()
        if not force and t-last['s']<.5:
            return
        before=len(marks)
        mark(t)
        if t>cap:
            if len(marks)>before:save()
            return
        best=model.getBestSol()
        obj=float(model.getSolObjVal(best))
        if obj<trace[-1]['obj']-1e-7:
            trace.append(dict(s=t,actions=extract(engine,model,best,n),obj=obj))
        dual=float(model.getDualbound())
        gap=float(model.getGap())
        last=dict(s=t,index=len(trace)-1,dual=dual if abs(dual)<1e19 else None,
                  gap=gap if gap<1e19 else None,nodes=model.getNNodes())
        if len(marks)>before or t-saved>30:
            save();saved=t
    watcher=Observer()
    watcher.observe=observe
    model.includeEventhdlr(watcher,'trace','Record incumbents and bounds on solver clock')
    rec.update(pre_s=time.perf_counter()-wall,variables=engine.original_variables,constraints=engine.original_constraints,
               arcs=len(engine.x),version=[model.getMajorVersion(),model.getMinorVersion(),model.getTechVersion()],
               solver_seconds_configured=model.getParam('limits/time'))
    assert rec['solver_seconds_configured']==7200.
    save()
    model.optimize()
    solve_clock=model.getSolvingTime()
    end=time.perf_counter()-wall
    assert not watcher.error,watcher.error
    state=str(model.getStatus())
    observe(True)
    assert state in ('optimal','timelimit','memlimit','gaplimit'),state
    proof=(state=='optimal' and solve_clock<=cap and last['gap']==0)
    # For early memory or gap termination only mark actually reached checkpoints.
    if proof:
        mark(cap+1,True)
    elif state=='timelimit':
        mark(cap+1)
    else:
        mark(solve_clock)
    rec.update(status=state,solver_clock_s=solve_clock,wall_s=end,optimal=proof,
               peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    model.freeProb()
    for q in trace:
        acts=q['actions']
        audit=replay(source,acts,n,p)
        with torch.no_grad():
            tensor=d.MCVRPPDTW.get_costs(inp,torch.tensor([acts],dtype=torch.long))[0].item()
        assert abs(audit['objective']-q['obj'])<.02 and abs(tensor-audit['objective'])<.02
        q.update(audit=audit,tensor=tensor)
    rec.update(first_service_s=next((q['s'] for q in trace if q['audit']['total']),None),
               improved_s=next((q['s'] for q in trace if q['obj']<baseline-1e-5),None),
               ended=stamp())
    assert all(trace[v['index']]['s']<=v['s']<=int(k) for k,v in marks.items())
    write(out,rec)
    print(phase,n,i,state,trace[-1]['audit']['total'],solve_clock,end,flush=True)

if __name__=='__main__':
    n,i=map(int,sys.argv[1:3])
    phase=sys.argv[3]
    assert n in PLAN['sizes'] and phase in ('development','formal')
    assert 0<=i<(1 if phase=='development' else PLAN['formal_per_size'])
    solve(n,i,phase)
