"""Build a common route library and verify each clock, all service identities and loads."""
from generate import *
from efficient import labels
from access import blocks,edges
from residual import metrics
P=D/'pools_b'
def peak(items):
    v=[(a['dep'],a['ret']+5/60)for a in items]
    return max((sum(s<=t and e>t+1e-12 for s,e in v) for t,_ in v),default=0)
def assemble(n,i,x,b,out,bonus=()):
    dep=b['pax']['departures'];lim,_=blocks(b);cap=cargo(n,x,b)
    firm={k-n for k in cap};fleet=b['extra']
    xy=[x['depot']]+x['loc'];w=x['time_windows']
    def travel(a,c):return math.dist(xy[a],xy[c])*10/25
    def trip(r,src,host=-1):
        r=list(r)
        assert all(1<=v<=2*n for v in r) and len(set(r))==len(r)
        ids=sorted(k for k in r if k<=n and not x['node_type'][k-1])
        assert set(ids)<=firm and set(k for k in r if k<=n)==set(k-n for k in r if k>n)
        if host<0:
            assert len(ids)>=4 and len(ids)*2==len(r)
            t,back,_=schedule(x,n,r)
            if src!='initial':t=max(t,back-3)
            latest=16.;prev=0
            for v in reversed(r):
                lo,hi=w[v-1]
                latest=min(cap.get(v,hi),latest-.05-travel(v,prev))
                assert latest>=lo-1.e-10,(n,i,src,v,latest,lo)
                prev=v
            assert t<=latest-travel(0,prev)+1.e-10
            fixed=None
        else:
            orig=b['original'][host]
            assert [a for a in r if x['node_type'][a-1]]==orig
            t,_,fixed=schedule(x,n,orig)
        z=metrics(x,n,r,t,fixed,False,cap if host<0 else None)
        if host>=0:assert z[5]<=lim[host]+1.e-10
        prev=0;now=t;late={}
        for v in r:
            now=max(now+travel(prev,v),w[v-1][0])
            if fixed and v in fixed:now=fixed[v]
            if v>n and not x['node_type'][v-1]:late[v-n]=max(0.,60*(now-w[v-1][1]))
            now+=.05;prev=v
        assert abs(sum(late.values())-z[-1])<1e-6
        return dict(source=src,path=r,host=host,ids=ids,dep=t,ret=z[5],km=z[0],energy=z[1],kgkm=z[2],co=z[4],late=late)
    pool=[];seen=set();count=collections.Counter()
    def add(r,src):
        count[src]+=1
        if tuple(r)in seen:return
        seen.add(tuple(r))
        pool.append(trip(r,src))
    for r in fleet:add(r,'initial')
    assert len(pool)==len(fleet)
    raw=read(P/f'{n}_{i:02d}.json');assert raw['id']==b['id']
    for rr in raw['jobs']:
        for r in rr['found']+rr['paths']:add(r,rr['arm'])
    for q in read(A/'efficient_a/choices.json'):
        if (q['n'],q['i'])==(n,i):
            for r in q['left']:add(r,'remove')
    for r in bonus:add(r,'extra_search')
    allgoods=collections.defaultdict(set)
    for u in edges(x,n,b,lim):
        if u['order']in firm and not u['handle']:allgoods[u['trip']].add(u['order'])
    for j,g in allgoods.items():
        rr=b['original'][j];km,energy,*_=metrics(x,n,rr,dep[j],schedule(x,n,rr)[2])
        for ids,(_,r) in labels(x,n,rr,frozenset(g),lim[j]).items():
            if not ids:continue
            z=trip(r,'bus',j);assert set(z['ids'])==ids
            z.update(km=z['km']-km,energy=z['energy']-energy)
            pool.append(z);count['bus']+=1
    obj=dict(n=n,i=i,id=b['id'],base_km=b['pax']['km'],base_energy=b['pax']['energy_kwh'],count=count,initial=len(fleet),pool=pool)
    write(out/f'{n}_{i:02d}.json',obj)
    return obj
def main(out,start,stop):
    t=time.monotonic()
    for n,i,x,b in locked():
        if not start<=i+(n==200)*32<stop:continue
        z=assemble(n,i,x,b,out)
        print(n,i,len(z['pool']),z['count']['bus'],round(time.monotonic()-t,1),flush=True)
if __name__=='__main__':main(fresh(),int(sys.argv[2]),int(sys.argv[3]))
