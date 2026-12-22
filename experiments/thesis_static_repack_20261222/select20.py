"""Exact cover in a finite common route pool. Fleet constraints added by checking the maximum overlap."""
from generate import *
from routes import peak
from ortools.sat.python import cp_model as cp
S=10**8
M=10000*S
def assess(a,idx):
    pool=a['pool'];paths=[pool[j]for j in idx]
    pure=[z for z in paths if z['host']<0]
    bus=[z for z in paths if z['host']>=0]
    assert len({z['host']for z in bus})==len(bus)
    goods=[k for z in paths for k in z['ids']]
    assert sorted(goods)==sorted(k for z in pool[:a['initial']]for k in z['ids']) and len(set(goods))==len(goods)
    late={int(k):v for z in paths for k,v in z['late'].items()}
    return dict(idx=sorted(idx),trips=len(pure),moved=sum(len(z['ids'])for z in bus),co=sum(z['co']for z in bus),
        km=a['base_km']+sum(z['km']for z in paths),energy=a['base_energy']+sum(z['energy']for z in paths),
        peak=peak(pure),late=late,minutes=sum(late.values()),timely=sum(v<=1.e-8 for v in late.values()))
def valid(o,c,guard=True):
    return (o['trips']<=c['trips'] and (not guard or o['peak']<=c['peak']) and o['km']<=c['km']+2e-7 and
        o['energy']<=c['energy']+2e-7 and all(v<=c['late'][k]+1.e-8 for k,v in o['late'].items()))
def optimize(a,cap,share,guard=True,budget=2.,hint=None):
    t=time.monotonic();pool=a['pool'];m=cp.CpModel()
    chosen={};obj=[];groups=collections.defaultdict(list);hosts=collections.defaultdict(list)
    for i,z in enumerate(pool):
        if z['host']>=0 and not share:continue
        if any(v>cap['late'][int(k)]+1e-8 for k,v in z['late'].items()):continue
        v=m.new_bool_var('');chosen[i]=v
        for k in z['ids']:groups[k].append(v)
        if z['host']>=0:hosts[z['host']].append(v)
        obj.append((M*int(z['host']<0)+round(S*z['km']))*v)
    assert sorted(groups)==sorted(cap['late'])
    for k,g in sorted(groups.items()):m.add_exactly_one(g)
    for h,g in hosts.items():m.add_at_most_one(g)
    for name in ['km','energy']:
        delta=cap[name]-a['base_'+name]
        m.add(sum(round(S*pool[i][name])*v for i,v in chosen.items())<=round(S*delta)+10)
    m.add(sum(v for i,v in chosen.items()if pool[i]['host']<0)<=cap['trips'])
    m.minimize(sum(obj))
    best=cap if hint is None or not valid(hint,cap,guard) else hint
    for i,v in chosen.items():m.add_hint(v,int(i in best['idx']))
    c=cp.CpSolver();p=c.parameters
    p.num_search_workers=1;p.random_seed=261222201;p.linearization_level=2
    p.max_deterministic_time=budget
    cuts=0;spent=0;bound=0;proof=False
    for _ in range(50):
        status=c.solve(m);spent+=c.response_proto.deterministic_time
        if status not in (cp.OPTIMAL,cp.FEASIBLE):break
        sel=[i for i,v in chosen.items()if c.value(v)]
        o=assess(a,sel)
        bound=c.best_objective_bound/M
        if guard and o['peak']>cap['peak']:
            assert status==cp.OPTIMAL or status==cp.FEASIBLE
            times=sorted({pool[i]['dep'] for i in sel if pool[i]['host']<0})
            pure={i:v for i,v in chosen.items()if pool[i]['host']<0}
            def covers(i,t):return pool[i]['dep']<=t and pool[i]['ret']+5/60>t+1e-12
            for d in times:
                if sum(covers(i,d)for i in sel if i in pure)>cap['peak']:
                    m.add(sum(v for i,v in pure.items()if covers(i,d))<=cap['peak']);cuts+=1
            continue
        if not valid(o,cap,guard):
            m.add(sum(chosen[i]for i in sel)<=len(sel)-1);cuts+=1;continue
        if (o['trips'],round(o['km'],7))<=(best['trips'],round(best['km'],7)):best=o
        proof=status==cp.OPTIMAL;break
    assert valid(best,cap,guard)
    return dict(**{k:v for k,v in best.items()if k not in ('elapsed','status','cuts','bound','det','num','opt')},
        opt=proof,elapsed=time.monotonic()-t,status=c.status_name(status),cuts=cuts,bound=bound,det=spent,num=len(chosen))
def case(a,budget=2.):
    init=assess(a,range(a['initial']))
    pure=optimize(a,init,False,budget=budget)
    free=optimize(a,init,True,budget=budget,hint=pure)
    guard=optimize(a,pure,True,budget=budget)
    flex=optimize(a,pure,True,False,budget=budget,hint=guard)
    return dict(initial=init,pure=pure,original=free,guard=guard,flex=flex)
def main(out,path,budget=2.):
    for f in sorted(path.glob('???_??.json')):
        a=read(f);r=case(a,budget);write(out/f.name,r)
        print(f.stem,[str(v['trips'])+(''if v.get('opt',True)else '?') for v in r.values()],round(sum(v.get('elapsed',0)for v in r.values()),2),flush=True)
if __name__=='__main__':main(fresh(),D/sys.argv[2],float(sys.argv[3]))

