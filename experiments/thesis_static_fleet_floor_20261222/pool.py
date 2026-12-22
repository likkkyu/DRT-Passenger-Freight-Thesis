"""For each instance enumerate disjoint sets of WHOLE archived trips then assign vehicles exactly.
Do not generate a new stop order. Ranking equals the historical coverage, fleet, trips lexicographic rule.
"""
from clocks import *
def ids(u):
    while u:
        b=u&-u;yield b.bit_length()-1;u-=b
def members(q):return sum(1<<(u-1) for u in q if u<=50)
def catalog(i):
    return sorted({tuple(q) for (k,f,m),r in R.items() if k==i for name in ('pool_only','plan') for q in r[name]['routes']})
def enumerate_pool(i,tol):
    Q=catalog(i)
    mask=[members(q) for q in Q]
    entries=[compile_route(i,q,tol) for q in Q]
    sets=[(0,0,51)]
    for j,v in enumerate(mask):
        if entries[j] is None:continue
        sets+= [(s+(1<<j),a|v,min(m,v.bit_count())) for s,a,m in sets if not (a&v) and s.bit_count()<9]
    finish={0:(-5,[])};alloc={0:[]};results=[]
    for s,a,m in sets:
        if s:
            best=math.inf
            for j in ids(s):
                rem=s^(1<<j)
                if rem not in finish:continue
                v=journey(entries[j],finish[rem][0]+5)
                if v and v[2]<best:
                    best=v[2];finish[s]=(best,finish[rem][1]+[j])
            sub=s;best=10
            while sub:
                if sub & (s&-s) and sub in finish:
                    k=len(alloc[sub^s])+1
                    if k<best:alloc[s]=alloc[sub^s]+[finish[sub][1]];best=k
                sub=(sub-1)&s
        results.append((s,a,m,len(alloc[s])))
    return Q,results,alloc
def offer(i,Q,alloc,s,tol,f,m):
    idx=list(ids(s));routes=[Q[j] for j in idx]
    chains=[[idx.index(j) for j in chain] for chain in alloc[s]]
    a=assign(i,routes,chains,tol)
    data=extract(i,a,f,m,tol)
    return a,data
def run(out):
    results=[];inventory=[]
    with (out/'solutions.jsonl').open('x') as file:
        for i in range(32):
            for tol in ((.006,0.) if i==3 else (.006,)):
                Q,sets,alloc=enumerate_pool(i,tol)
                inventory.append(dict(i=i,tol=tol,trips=len(Q),sets=len(sets)))
                for f in [5,6]:
                    orig=R[i,f,4]['plan'];old=extract(i,orig,f,4)
                    pm=sum(1<<(u-1) for u in old['p'])
                    cm=sum(1<<(u-1) for u in old['served'])
                    retain=sum(1<<Q.index(tuple(q)) for q in orig['routes'] if members(q)&pm)
                    for m in range(1,7):
                        valid=[(a.bit_count(),-v,-s.bit_count(),s,a) for s,a,k,v in sets if k>=m and v<=f]
                        for condition in ('free','pax_ids','pax_trips','all_ids'):
                            group=[q for q in valid if condition=='free' or (condition=='pax_ids' and q[4]&pm==pm) or (condition=='pax_trips' and q[3]&retain==retain) or (condition=='all_ids' and q[4]&cm==cm)]
                            row=dict(i=i,tol=tol,cap=f,m=m,condition=condition,old=len(old['served']),old_trips=old['trips'],old_pax=len(old['p']),sets=len(group))
                            if not group:
                                results.append(row);continue
                            group.sort(reverse=True);best=group[0][:3];ties=[v for v in group if v[:3]==best]
                            win=min(ties,key=lambda v:((pm&~v[4]).bit_count(),(cm&~v[4]).bit_count(),v[3]))
                            s=win[3]
                            sol,z=offer(i,Q,alloc,s,tol,f,m)
                            if i!=3:
                                strict=assign(i,sol['routes'],[[j for j,_ in seq] for seq in sol['chains']],0.)
                                if strict is None:row['strict_transfer']=0
                                else:
                                    extract(i,strict,f,m,0.);row['strict_transfer']=1
                            row.update(total=best[0],fleet=-best[1],trips=-best[2],pax=len(z['p']),cargo=len(z['c']),ties=len(ties),
                                min_loss=min((pm&~v[4]).bit_count() for v in ties),max_loss=max((pm&~v[4]).bit_count() for v in ties))
                            results.append(row)
                            print(json.dumps(dict(i=i,tol=tol,f=f,m=m,condition=condition,**sol),separators=(',',':')),file=file)
    keys=list(dict.fromkeys(k for r in results for k in r))
    table(out/'selected.csv',[{k:r.get(k) for k in keys} for r in results])
    table(out/'inventory.csv',inventory)
    print('strict transfer exceptions',sum(r.get('strict_transfer')==0 for r in results))
    for f in [5,6]:
        for cond in ['free','pax_ids','pax_trips','all_ids']:
            print(f,cond)
            for m in range(1,7):
                g=[r for r in results if r['cap']==f and r['m']==m and r['condition']==cond and r['tol'] and r['sets']]
                print(m,len(g),*[sum(r[k] for r in g) for k in ('total','trips','min_loss','max_loss')])
if __name__=='__main__':run(fresh(sys.argv[1]))
