"""Preserve the M4 plan at original times and on its original vehicle: add complete unused archived routes only."""
from pool import *
def feasible(i,f,m,tol,baseline):
    base=extract(i,baseline,f,4,tol)
    ids=base['served']
    candidates=[q for q in catalog(i) if len(q)>=2*m and not ids.intersection(q)]
    initial=[list(seq) for seq in baseline['chains']]
    best=None
    def walk(trips,chain,used,touched):
        nonlocal best
        v=dict(routes=trips,chains=chain)
        r=extract(i,v,f,m,tol)
        check(r['p'].items()>=base['p'].items() and r['c'].items()>=base['c'].items(),'timing')
        key=(len(r['served']),-len(chain),-len(trips),len(r['timely']),-r['km'])
        if best is None or key>best[0]:best=(key,v,r)
        if len(trips)==9:return
        for u,q in enumerate(candidates):
            if used.intersection(q):continue
            for j in range(min(f,len(chain)+1)):
                seq=chain[j] if j<len(chain) else []
                for k in range(len(seq)+1):
                    ready=seq[k-1][1][2]+5 if k else 0.
                    next_dep=seq[k][1][0] if k<len(seq) else math.inf
                    t=journey(compile_route(i,q,tol),ready)
                    if not t or t[2]+5>next_dep+EPS:continue
                    trial=seq[:k]+[[len(trips),t]]+seq[k:]
                    walk(trips+[q],chain[:j]+[trial]+chain[j+1:],used|{n for n in q if n<=50},touched+[u])
    walk(list(baseline['routes']),initial,ids,[])
    _,v,r=best
    return v,dict(total=len(r['served']),extra=len(r['served']-base['served']),more_pax=len(r['p'])-len(base['p']),
        more_cargo=len(r['c'])-len(base['c']),more_timely=len(r['timely']-base['timely']),more_trips=r['trips']-base['trips'],more_vehicles=r['vehicles']-base['vehicles'],more_km=r['km']-base['km'])
def run(out):
    results=[];solutions=[]
    for f in [5,6]:
        for i in range(32):
            v=R[i,f,4]['plan']
            for tol in [.006,0.]:
                if tol==0. and i==3:continue
                baseline=v if tol else assign(i,v['routes'],[[j for j,_ in chain] for chain in v['chains']],0.)
                for m in [1,2,3,4]:
                    z,row=feasible(i,f,m,tol,baseline)
                    key=dict(i=i,cap=f,m=m,tol=tol)
                    results.append(dict(**key,**row))
                    if row['extra']:solutions.append(dict(**key,**z))
    table(out/'cases.csv',results)
    save(out/'changes.json',solutions)
    for f in (5,6):
        for tol in (.006,0):
            for m in (1,2,3,4):
                g=[r for r in results if r['tol']==tol and r['cap']==f and r['m']==m]
                print(f,tol,m,len(g),sum(r['extra']>0 for r in g),*[round(sum(r[k] for r in g),3) for k in ('extra','more_pax','more_cargo','more_timely','more_trips','more_vehicles','more_km')])
if __name__=='__main__':run(fresh(sys.argv[1]))
