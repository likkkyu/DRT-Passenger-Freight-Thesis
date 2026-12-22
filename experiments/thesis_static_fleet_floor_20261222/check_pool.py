"""Cross-check the selected maxima without max-plus bounds or trip-subset partition recurrence.
Locate the earliest time allowed by ride and duration via bisection. Enumerate single-vehicle chains,
then build up to six vehicles from disjoint chains. Validate each recorded optimum and extremal passenger losses.
"""
from paired import *
def verify_case(i,tol,ledger):
    x=X[i];xy=[x['depot']]+x['loc']
    routes=set()
    for (j,_,_),r in R.items():
        if j==i:
            for stage in ('plan','pool_only'):
                routes.update(tuple(q) for q in r[stage]['routes'])
    routes=sorted(routes)
    orders=[frozenset(k for k in r if k<=50) for r in routes]
    types=pax(i)
    distance=[[24*math.dist(a,b) for b in xy] for a in xy]
    tw=[None]+[[(t-10)*60 for t in w] for w in x['time_windows']]
    def run(j,dep):
        dur=-1e6;late=-1e6;t=dep;prev=0;times={}
        for k in routes[j]:
            t=max(t+distance[prev][k],tw[k][0])
            if k<=50:
                late=max(late,t-tw[k][1]);times[k]=t+3
            elif k-50 in types:
                dur=max(dur,t-times[k-50]-min(70.,30+distance[k-50][k]))
            t+=3;prev=k
        t+=distance[prev][0]
        return max(dur,t-dep-180),max(late,t-360),t
    earliest={}
    for j in range(len(routes)):
        L,H=0.,360.
        if run(j,H)[0]>tol+1e-8:continue
        for _ in range(46):
            c=(L+H)/2
            if run(j,c)[0]>tol+1e-9:L=c
            else:H=c
        if run(j,H)[1]<=tol+1e-8:earliest[j]=H
    single={}
    def vehicle(selected,done,ready):
        if len(selected)==9:return
        for j,d in earliest.items():
            if not orders[j].isdisjoint(done):continue
            lo,hi,t=run(j,max(d,ready))
            if max(lo,hi)>tol+1e-8:continue
            key=selected|{j};u=done|orders[j]
            single[key]=u
            vehicle(key,u,t+5.)
    vehicle(frozenset(),frozenset(),0.)
    teams={frozenset():(0,frozenset())}
    frontier=list(teams.items())
    for f in range(1,7):
        nxt=[]
        for s,(_,d) in frontier:
            for t,e in single.items():
                if len(s)+len(t)>9 or not d.isdisjoint(e):continue
                q=s|t
                if q not in teams:
                    teams[q]=(f,d|e);nxt.append((q,teams[q]))
        frontier=nxt
    candidates=[(s,vs,d,min([len(orders[v]) for v in s]+[51])) for s,(vs,d) in teams.items()]
    for f in (5,6):
        fixed={tuple(u) for u in R[i,f,4]['plan']['routes']}
        required=set(k for q in fixed for k in q if k<=50)
        persons=required&types
        must={routes.index(q) for q in fixed if not persons.isdisjoint(q)}
        for m in range(1,7):
            for name in ('free','pax_ids','pax_trips','all_ids'):
                vals=[]
                for s,count,d,floor in candidates:
                    if count>f or floor<m:continue
                    if name=='pax_ids' and not persons<=d:continue
                    if name=='pax_trips' and not must<=s:continue
                    if name=='all_ids' and not required<=d:continue
                    vals.append(((len(d),-count,-len(s)),len(persons-d)))
                z=ledger[i,tol,f,m,name]
                check(len(vals)==int(z['sets']),'sets',i,f,m,name,len(vals),z)
                if not vals:continue
                win=max(v[0] for v in vals)
                loss=[v for key,v in vals if key==win]
                check((int(z['total']),-int(z['fleet']),-int(z['trips']))==win and (min(loss),max(loss))==(int(z['min_loss']),int(z['max_loss'])),'winner')
    return len(teams),len(single)
def main(out):
    with (D/'pool_a/selected.csv').open(encoding='utf-8-sig') as src:ledger={(int(r['i']),float(r['tol']),int(r['cap']),int(r['m']),r['condition']):r for r in csv.DictReader(src)}
    cases=[]
    for i in range(32):
        for tol in ([.006,0.] if i==3 else [.006]):
            a,b=verify_case(i,tol,ledger);cases.append(dict(i=i,tol=tol,match=48,fleet_sets=a,single_sets=b))
    table(out/'proof.csv',cases)
    print('agreement',sum(c['match'] for c in cases))
if __name__=='__main__':main(fresh(sys.argv[1]))
