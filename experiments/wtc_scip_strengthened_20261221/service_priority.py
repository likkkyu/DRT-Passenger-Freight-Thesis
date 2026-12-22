"""Service-count first, followed by original cost, with one total wall budget.

A per-instance bound certifies that one rejection outweighs all non-rejection
costs. Stage one uses the same constraints with an integer rejection objective;
stage two retains the original objective and every potentially improving route.
"""
import math
import sys
import time
import traceback
from benchmark import (here,read,write,sha,stamp,digest,config,pilot,tensors,
                       seeds,reset,decode,replay,extract,StrengthenedSCIP)
from scip_selective import scalar_cost
from pyscipopt import Eventhdlr, SCIP_EVENTTYPE, SCIP_PARAMEMPHASIS, quicksum


def secondary_upper_bound(sample,c,p,K):
    """Upper bound on non-rejection costs of any physically feasible route."""
    n=len(sample['loc'])//2
    distance=K*c['MAX_TRIP_TIME']*c['VEHICLE_SPEED']
    weight=c['PASSENGER_CAPACITY']*c['PASSENGER_WEIGHT_KG']+c['CARGO_CAPACITY']*c['CARGO_UNIT_WEIGHT_KG']
    energy=distance*c['ENERGY_BASE']*(1+weight/c['ENERGY_WEIGHT_REF'])*c['ELECTRICITY_PRICE']
    late_p=late_f=0.
    for i in range(n,2*n):
        late=max(0.,(c['OPERATION_END']-sample['time_windows'][i][1])*60)
        if sample['node_type'][i]==1:
            late_p+=late
        else:
            late_f+=late
    max_rate=max(c['CARGO_DELAY_COST'],c['CARGO_DELAY_COST_30_60'],c['CARGO_DELAY_COST_60_PLUS'])
    return (c['ALPHA_ENERGY']*energy/p['energy_cost_raw']
            +c['ALPHA_DELAY']*(late_p*c['PASSENGER_DELAY_COST']/p['passenger_delivery_delay_cost_raw']
                               +late_f*max_rate/p['cargo_delay_cost_raw'])
            +c['ALPHA_VEHICLE']*K*c['VEHICLE_COST']/max(1.,p['vehicle_cost_norm']))


class Observer(Eventhdlr):
    error=None
    def eventinit(self):
        self.model.catchEvent(SCIP_EVENTTYPE.BESTSOLFOUND,self)
    def eventexit(self):
        self.model.dropEvent(SCIP_EVENTTYPE.BESTSOLFOUND,self)
    def eventexec(self,event):
        try:
            self.capture()
        except Exception:
            self.error=traceback.format_exc()
            self.model.interruptSolve()


def solve(n,i,mode):
    import decoder as d
    import torch
    plan=read(here/'plan.json')
    cap=plan['cutoffs'][str(n)][-1]
    row=read(here/f'data_{n}.json')[i]
    assert row['scenario']==digest(row['sample'])==plan['case_refs'][f'{n}_{i}']['scenario']
    cfg=config(n);p=cfg['profile'];c=cfg['config'];kw=cfg['kwargs']
    d.ac.Config.set_normalization_profile(n,p)
    assert d.ac.parameters(d.ac.Config)==c and d.ac.profile(n)==p
    assert torch.get_num_threads()==torch.get_num_interop_threads()==1
    K=(n+5)//6
    source=row['sample']
    exact=source.copy()
    for key,capacity in [('demand_passenger',15),('demand_cargo',20)]:
        exact[key]=[round(x*capacity)/capacity for x in source[key]]
        assert max(abs(x-y) for x,y in zip(exact[key],source[key]))<1e-7
    bound=secondary_upper_bound(source,c,p,K)
    assert bound<c['ALPHA_REJECT'],('Service ordering not certified',bound)
    out=here/'raw'/f'{n}_{i}_{mode}_priority.json'
    assert not out.exists()
    began=time.perf_counter()
    elapsed=lambda:time.perf_counter()-began
    inp=d.default_collate([tensors(source)])
    trace=[]
    phases=[]
    best=[None]
    def candidate(actions,stage,at=None):
        t=elapsed() if at is None else at
        if t>cap:
            return
        objective=scalar_cost(exact,actions,c,p)['objective']
        served=n-actions.count(2*n+1)
        if best[0] is None or objective<best[0]['objective']-1e-7:
            record=dict(s=t,stage=stage,actions=actions,objective=objective,served=served)
            trace.append(record);best[0]=record

    fallback=[2*n+1]*n
    candidate(fallback,'fallback')
    if mode=='common':
        seed,_=seeds(n,i,0,'GA',True)
        order=pilot.initial(n,seed)
        reset(d)
        with torch.no_grad():cost,warm=decode(d,inp,kw,n,order)
        ref=plan['case_refs'][f'{n}_{i}']
        assert digest(order)==ref['init'] and abs(cost-ref['first'][0])<.02
        audit=replay(source,warm,n,p)
        assert [audit['total'],audit['plan_sha'][:20]]==ref['first'][1:]
        candidate(warm,'common')
    initial=best[0]['objective']
    def phase(name,deadline):
        engine=StrengthenedSCIP(c,p,vehicles=K,time_limit=cap,threads=1,seed=plan['seed'],
                                verbose=False,min_completed_per_dispatch=4,feasibility_tolerance=1e-7)
        model=engine.build(exact)
        model.setRealParam('limits/memory',float(plan['memory_mb']))
        if name=='service':
            # The objective uses only integer accept variables. The remaining
            # cost variables can safely be eliminated by SCIP presolving.
            model.setObjective(n-quicksum(engine.z.values()),'minimize')
            model.setEmphasis(SCIP_PARAMEMPHASIS.FEASIBILITY)
            model.setIntParam('parallel/maxnthreads',1)
            model.setIntParam('randomization/randomseedshift',plan['seed'])
            model.setRealParam('numerics/feastol',1e-7)
            model.setRealParam('limits/gap',0.)
            model.setRealParam('limits/memory',float(plan['memory_mb']))
        # Safe objective-based filter: lower service count necessarily costs
        # more than the known feasible route by the certified strict bound.
        model.addCons(quicksum(engine.z.values())>=best[0]['served'])
        assert engine.add_route_start(best[0]['actions'])
        def capture():
            sol=model.getBestSol()
            if sol is None or elapsed()>deadline:
                return
            candidate(extract(engine,model,sol,n),name)
        watcher=Observer()
        watcher.capture=capture
        model.includeEventhdlr(watcher,'incumbent','Capture best feasible routes before deadline')
        prep=elapsed()
        if prep>=deadline:
            model.freeProb()
            phases.append(dict(name=name,state='build_exceeded',pre_s=prep))
            return
        model.setRealParam('limits/time',max(.001,deadline-prep-.02))
        model.optimize()
        finish=elapsed()
        assert not watcher.error,watcher.error
        capture()
        status=str(model.getStatus())
        assert status in ('timelimit','optimal','gaplimit'),status
        dual=float(model.getDualbound())
        phases.append(dict(name=name,state=status,pre_s=prep,end_s=finish,clock=model.getSolvingTime(),
                           dual=dual if abs(dual)<1e19 else None,vars=engine.original_variables,
                           cons=engine.original_constraints,nodes=model.getNNodes()))
        model.freeProb()

    phase('service',cap*.5)
    if elapsed()<cap:
        phase('cost',cap)
    for q in trace:
        audit=replay(source,q['actions'],n,p)
        with torch.no_grad():tensor=d.MCVRPPDTW.get_costs(inp,torch.tensor([q['actions']],dtype=torch.long))[0].item()
        assert abs(tensor-q['objective'])<.02 and abs(audit['objective']-q['objective'])<.02
        q.update(audit=audit,tensor=tensor)
    final=best[0]
    write(out,dict(n=n,i=i,mode=mode,variant='priority',scenario=row['scenario'],plan=sha(here/'plan.json'),
                   cap=cap,initial=initial,secondary_bound=bound,trace=trace,phases=phases,
                   elapsed=elapsed(),served=final['served'],objective=final['objective'],ended=stamp()))
    print(out.name,final['served'],final['objective'],phases,flush=True)

if __name__=='__main__':
    solve(int(sys.argv[1]),int(sys.argv[2]),sys.argv[3])
