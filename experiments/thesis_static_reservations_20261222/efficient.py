"""Independent search over passenger stops and freight nodes. Minimise system km at each load count."""
from residual import *
def labels(x,n,r,orders,limit):
    dep,ret,s=schedule(x,n,r)
    xy=[x['depot']]+x['loc'];w=x['time_windows'];cand=sorted(orders)
    dist=[[math.dist(a,v)*10 for v in xy] for a in xy]
    best={};front=collections.defaultdict(list)
    people=[0]
    for v in r:people.append(people[-1]+(1 if v<=n else -1))
    def expand(path,pos,unseen,carried,kg,t,d):
        u=path[-1] if path else 0
        v=r[pos] if pos<len(r)else 0
        target=s[v]if v else limit
        if t+dist[u][v]/25>target+TOL:return
        if any(t+dist[u][a+n]/25>w[a+n-1][1]+TOL for a in carried):return
        key=(pos,unseen,carried,u)
        pool=front[key]
        if any(h<=t and m<=d for h,m in pool):return
        pool[:]=[(h,m)for h,m in pool if h<t or m<d];pool.append((t,d))
        if not v and not carried:
            val=d+dist[u][0]
            group=orders-unseen
            if group not in best or best[group][0]>val:best[group]=val,path
        if v and people[pos+1]+len(carried)<=6:
            expand(path+(v,),pos+1,unseen,carried,kg,target+.05,d+dist[u][v])
        if people[pos] or target-t<.05-TOL:return
        for a in sorted(carried|unseen):
            inbound=a in unseen
            z=a if inbound else a+n
            qty=kg+round(20*x['demand_cargo'][z-1])
            if qty>20 or (inbound and len(carried)>=6):continue
            lo,hi=w[z-1];start=max(lo,t+dist[u][z]/25)
            if start>hi+TOL or start+.05+dist[z][v]/25>target+TOL:continue
            expand(path+(z,),pos,unseen-{a},carried^{a},qty,start+.05,d+dist[u][z])
    expand((),0,orders,frozenset(),0,dep,0.)
    return best
def check(out):
    table1=[];saved=[];t=time.monotonic()
    ref={(int(z['n']),int(z['i'])):z for z in rows(D/'serve_a/served.csv')if z['handle']=='0'and z['tail']=='1'and z['auto']=='0'}
    for n,i,key,x,_ in pairs():
        b=read(B/f'{n}_{i:02d}.json');assert key==b['id']
        lim,_=blocks(b);cargo=frozenset(k for r in b['extra']for k in r if k<=n)
        c=collections.defaultdict(set)
        for u in edges(x,n,b,lim):
            if not u['handle'] and u['order']in cargo:c[u['trip']].add(u['order'])
        mix={frozenset():(0.,{})}
        for j,opts in sorted(c.items()):
            z=labels(x,n,b['original'][j],frozenset(opts),lim[j])
            assert all(frozenset([k]) in z for k in opts)
            base=z[frozenset()][0]
            combined=mix.copy()
            for a,(d,plan)in mix.items():
                for g,(length,path)in z.items():
                    if a&g or not g:continue
                    k=a|g;value=d+length-base
                    if k not in combined or value<combined[k][0]:combined[k]=(value,plan|{j:path})
            mix=combined
        front={};count=0
        for g,(d,edits)in mix.items():
            left=residual(n,x,b,g,False)
            if not left:continue
            count+=1
            km=d+left['km']+b['pax']['km']-b['full']['km']
            if len(g)in front and front[len(g)][0]<=km:continue
            front[len(g)]=(km,g,edits,left)
        witness=[]
        for k,(delta,taken,mods,f)in sorted(front.items()):
            ids,v=original(n,x,b,mods,lim,0)
            assert taken==ids and abs(v[0]+f['km']-b['full']['km']-delta)<1.e-7
            en=v[1]+f['energy']-b['full']['energy_kwh']
            witness.append(dict(n=n,i=i,k=k,delta=delta,energy=en,co=int(v[4]),extra=f['trips'],kgkm=v[2],bus_km=v[0],
                util=v[2]/(20*v[0]),late=f['late']-b['full']['cargo_late_min'],edits=mods,left=f['paths']))
        assert witness[-1]['k']==int(ref[n,i]['served'])
        assert witness[-1]['delta']<=float(ref[n,i]['dt_km'])+1.e-7
        upper=max(q['k']for q in witness if q['delta']<=1.e-8)
        best=max((q for q in witness if q['delta']<=1.e-8 and q['energy']<=1.e-8),key=lambda q:q['k'])
        shortest=min(witness,key=lambda q:q['delta'])
        for tag,z in [('most',witness[-1]),('protected',best),('shortest',shortest)]:
            table1.append(dict(tag=tag,upper=upper,allowed=count,**{k:v for k,v in z.items()if k not in ('edits','left')}))
        saved.extend(witness)
        if i%8==0 or i==31:print(n,i,len(saved),round(time.monotonic()-t,1),flush=True)
    table(out/'front.csv',table1);write(out/'choices.json',saved)
if __name__=='__main__':check(new())
