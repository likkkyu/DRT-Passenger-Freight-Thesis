"""Independent gap enumeration and checks on the final objective frontier."""
from keep import *
def brute(n,x,b,j,r,end):
    g=[k for k in range(1,n+1)if not x['node_type'][k-1]]
    w=x['time_windows'];coord=[x['depot']]+x['loc']
    def tt(a,c):return math.dist(coord[a],coord[c])*24
    target={};u=0;t=b['pax']['departures'][j]*60
    for a in r:
        t=max(t+tt(u,a),60*w[a-1][0])
        target[a]=t;u=a;t+=3
    assert abs(t+tt(u,0)-b['pax']['returns'][j]*60)<1.e-7
    for k in g:
        for p in range(len(r)+1):
            # A pickup cannot arrive later than its deadline or break the next fixed stop.
            start=b['pax']['departures'][j]*60 if p==0 else target[r[p-1]]+3
            when=max(start+tt(r[p-1]if p else 0,k),w[k-1][0]*60)
            if when>w[k-1][1]*60+1.e-8:continue
            if p<len(r) and when+3+tt(k,r[p])>target[r[p]]+1.e-8:continue
            for q in range(p,len(r)+1):
                path=r[:p]+[k]+r[p:q]+[k+n]+r[q:]
                h=0;on=set();handle=False;t=60*b['pax']['departures'][j];u=0
                for z in path:
                    t+=tt(u,z)
                    if z in target:
                        if t>target[z]+1.e-8:break
                        t=target[z]
                    else:
                        handle|=h>0;t=max(t,w[z-1][0]*60)
                        if t>w[z-1][1]*60+1.e-8:break
                    if z<=n:on.add(z)
                    else:on.remove(z-n)
                    h+=round(x['demand_passenger'][z-1]*15)
                    if len(on)>6:break
                    u=z;t+=3
                else:
                    if t+tt(u,0)<=60*end+1.e-8:yield (j,k,p,q,int(handle))
def check(out):
    src=read(B/'inputs.json')
    for k,h in src.items():assert sha(ROOT/k)==h
    amt=collections.Counter()
    allopts=read(D/'access_a/options.json');fleet=read(D/'access_a/fleet.json')
    choices=read(D/'efficient_a/choices.json');front=rows(D/'efficient_a/front.csv')
    ports=[];summary=[]
    for n,i,key,x,plans in pairs():
        b=read(B/f'{n}_{i:02d}.json')
        item,=[f for f in fleet if f['n']==n and f['i']==i]
        until={int(j):v for j,v in item['latest'].items()}
        rr=b['original'];base=b['pax'];seen=[]
        for chain in item['chains']:
            for a,idx in enumerate(chain):
                target=min(16,base['departures'][idx]+3,base['departures'][chain[a+1]]-1/12 if a+1<len(chain)else 16)
                assert abs(until[idx]-target)<1.e-10
                seen.append(idx)
        assert sorted(seen)==list(range(len(rr)))
        z={v for j,r in enumerate(rr) for v in brute(n,x,b,j,r,until[j])}
        ref={(v['trip'],v['order'],v['p'],v['q'],v['handle'])for v in allopts if v['n']==n and v['i']==i}
        assert z==ref,(n,i,z^ref)
        options=[v for v in choices if v['n']==n and v['i']==i]
        good={k for r in b['extra']for k in r if k<=n}
        for v in options:
            rem={k for r in v['left'] for k in r if k<=n}
            take=good-rem
            assert v['k']==len(take)
            assert v['left']==[[a for a in r if (a-1)%n+1 in rem]for r in b['extra']]
            assert all(len(r)>=8 for r in v['left'])
            moves=[];km=eng=0
            for j,r in enumerate(rr+v['left']):
                s=v['edits'].get(str(j),r)
                if j<len(rr):
                    assert [a for a in s if x['node_type'][a-1]]==r
                    moves+=[a for a in s if a<=n and not x['node_type'][a-1]]
                prev=0;kg=h=0
                for a in s+[0]:
                    x1=x['loc'][prev-1] if prev else x['depot'];x2=x['loc'][a-1] if a else x['depot']
                    dist=10*math.hypot(x1[0]-x2[0],x1[1]-x2[1])
                    km+=dist;eng+=dist*.18*(1+(65*h+kg)*.0001)
                    if not a:break
                    h+=round(15*x['demand_passenger'][a-1]);kg+=round(20*x['demand_cargo'][a-1])
                    prev=a
                assert h==kg==0
            assert len(moves)==len(take) and set(moves)==take
            assert abs(km-b['full']['km']-v['delta'])<1.e-7 and abs(eng-b['full']['energy_kwh']-v['energy'])<1.e-7
        prot,=[r for r in front if int(r['n'])==n and int(r['i'])==i and r['tag']=='protected']
        assert int(prot['upper'])==int(prot['k'])==max(v['k']for v in options if v['delta']<1.e-8 and v['energy']<1.e-8)
        v,=[v for v in options if v['k']==int(prot['k'])]
        after=before=span=0
        for j,r in v['edits'].items():
            idx=[m for m,a in enumerate(r)if x['node_type'][a-1]]
            for m,k in enumerate(r):
                if k>n or x['node_type'][k-1]:continue
                if m>max(idx):after+=1
                elif r.index(k+n)<max(idx):before+=1
                else:span+=1
        assert after+before+span==v['k']
        summary.append(dict(n=n,i=i,single=len(z),choices=len(options),protected=v['k'],after=after,internal=before,straddle=span))
    assert sum(v['single']for v in summary)==len(allopts)
    table(out/'cross.csv',summary)
    print(len(allopts),len(choices),len(summary))
if __name__=='__main__':check(new())
