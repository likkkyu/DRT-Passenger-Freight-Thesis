"""Enumerate admissible gaps exactly for individual freight requests on the synthetic passenger services."""
from keep import *
def blocks(b):
    starts=b['pax']['departures'];ends=b['pax']['returns']
    free=[];chains=[]
    for j in sorted(range(len(starts)),key=lambda j:(starts[j],j)):
        h=min(range(len(free)),key=lambda h:(free[h],h),default=None)
        if h is None or free[h]>starts[j]+TOL:
            h=len(free);free.append(0);chains.append([])
        chains[h].append(j);free[h]=ends[j]+5/60
    until={j:min(16.,starts[j]+3)for j in range(len(ends))}
    for group in chains:
        for i,j in zip(group,group[1:]):
            until[i]=min(until[i],starts[j]-5/60)
            assert until[i]>=ends[i]-TOL
    peak=max(sum(s<=v and t+5/60>v+TOL for s,t in zip(starts,ends))for v in starts)
    assert peak==len(chains)
    return until,chains
def edges(x,n,b,limit):
    w=x['time_windows'];xy=[x['depot']]+x['loc'];g=[k for k in range(1,n+1)if not x['node_type'][k-1]]
    def travel(a,z):return math.dist(xy[a],xy[z])*10/25
    for j,r in enumerate(b['original']):
        dep,ret,clock=schedule(x,n,r)
        assert math.isclose(dep,b['pax']['departures'][j]) and math.isclose(ret,b['pax']['returns'][j])
        slots=[];count=[0]
        for i,(a,d) in enumerate(zip([0]+r,r+[0])):
            if a:count.append(count[-1]+(1 if a<=n else -1))
            lo=clock[a]+.05 if a else dep
            hi=clock[d]if d else limit[j]
            if hi-lo-travel(a,d)>=.05-TOL:slots.append((i,a,d,lo,hi))
        assert count[-1]==0
        for k in g:
            l=k+n
            for p,u,v,start,finish in slots:
                pk=max(start+travel(u,k),w[k-1][0])
                if pk>w[k-1][1]+TOL or pk+.05+travel(k,v)>finish+TOL:continue
                for q,a,d,begin,end in slots:
                    if q<p:continue
                    if max(count[p:q+1])>=6:break
                    dl=max((pk+.05+travel(k,l)if p==q else begin+travel(a,l)),w[l-1][0])
                    if dl>w[l-1][1]+TOL or dl+.05+travel(l,d)>end+TOL:continue
                    z=r[:p]+[k]+r[p:q]+[l]+r[q:]
                    ans=dict(trip=j,order=k,p=p,q=q,pk=pk,dl=dl,handle=int(count[p]>0 or count[q]>0),
                              joint=int(any(count[p:q+1])),tail=int(q==len(r)),path=z)
                    yield ans
def maximum(eligible,rr,keys):
    keys=sorted(keys)
    if not keys:return []
    M=[[int((j,k) in eligible)for k in keys]for j in range(len(rr))]
    amt,pairs_=match(M)
    chosen=[eligible[j,keys[q]]for j,q in pairs_ if M[j][q]]
    assert amt==len(chosen)
    return chosen
def audit(n,x,b,u,limit):
    j=u['trip'];k=u['order'];l=n+k;r=b['original'][j];z=u['path']
    assert [a for a in z if a not in (k,l)]==r and len(z)==len(r)+2
    assert z.index(k)<z.index(l) and not x['node_type'][k-1]
    dep,ret,s=schedule(x,n,r)
    t=dep;prev=pax=kg=on=0;people=0;km=fkm=fmix=0.;h=False;extra_wait=0.
    xy=[x['depot']]+x['loc']
    for a in z+[0]:
        dist=math.dist(xy[prev],xy[a])*10
        km+=dist;fkm+=dist*kg;fmix+=dist*kg*int(people>0)
        t+=dist/25
        if not a:break
        lo,hi=x['time_windows'][a-1]
        if a in (k,l):
            h|=people>0
            start=max(t,lo)
            assert abs(start-u['pk' if a==k else 'dl'])<TOL and start<=hi+TOL
        else:
            start=s[a]
            assert t<=start+TOL
        assert lo-TOL<=start<=hi+TOL
        on+=1 if a<=n else -1
        people+=round(15*x['demand_passenger'][a-1]);kg+=round(20*x['demand_cargo'][a-1])
        assert 0<=on<=6 and 0<=kg<=20 and 0<=people<=15
        t=start+.05;prev=a
    assert t<=limit[j]+TOL and t<=min(16.,dep+3)+TOL and not people and not kg and not on
    assert h==u['handle'] and (fmix>0)==u['joint'] and (z[-1]==l)==u['tail']
    return km,fkm,fmix,t
def main(out):
    data=[];witness=[];cand=[];fleet=[]
    for n,i,key,x,plans in pairs():
        b=read(B/f'{n}_{i:02d}.json');assert b['id']==key
        rr=b['original'];limit,chains=blocks(b)
        fleet.append(dict(n=n,i=i,buses=len(chains),chains=chains,latest=limit))
        allg={k for k in range(1,n+1)if not x['node_type'][k-1]}
        full=[set(k for k in r if k<=n)for r in b['extra']];firm=set.union(set(),*full)
        opts=list(edges(x,n,b,limit))
        for z in opts:
            z['km'],z['kgkm'],z['co_kgkm'],z['ret']=audit(n,x,b,z,limit)
            cand.append(dict(n=n,i=i,**z))
        for tail in (0,1):
            for handle in (0,1):
                bank={};coloc=set();co_edges={}
                for z in opts:
                    if z['tail']>tail or z['handle']>handle:continue
                    cell=z['trip'],z['order']
                    if z['joint']:coloc.add(cell[1]);co_edges[cell]=z
                    if cell not in bank or z['km']<bank[cell]['km']:bank[cell]=z
                possible={k for j,k in bank}
                for kind,keys in [('input',allg),('booked',firm)]:
                    matchings=maximum(bank,rr,keys)
                    joint=maximum(co_edges,rr,keys)
                    active={v['trip']for v in matchings}
                    assert len(active)==len(matchings)==len({v['order']for v in matchings})
                    km=sum(v['km']for v in matchings)
                    xy=[x['depot']]+x['loc']
                    km+=sum(math.dist(xy[p],xy[q])*10 for j,r in enumerate(rr)if j not in active for p,q in zip([0]+r,r+[0]))
                    loaded=sum(v['kgkm']for v in matchings);shared=sum(v['co_kgkm']for v in matchings)
                    meta=dict(n=n,i=i,tail=tail,handle=handle,kind=kind)
                    fullok=[j for j,s in enumerate(full) if s<=possible]
                    whole=[j for j in fullok if len(maximum(bank,rr,full[j]))==len(full[j])]
                    data.append(dict(**meta,goods=len(keys),trips=len(rr),distinct=len(possible&keys),one=len(matchings),
                        co_single=len(coloc&keys),co_one=len(joint),extra=len(full),all_fit=len(fullok),single_transfer=len(whole),
                        km=km,delta_km=km-b['pax']['km'],kgkm=loaded,co_kgkm=shared,util=loaded/(20*km),actual_co=sum(v['joint']for v in matchings)))
                    witness.append(dict(**meta,selected=matchings,all_fit=fullok,single_transfer=whole))
    assert len(data)==512
    table(out/'access.csv',data);write(out/'options.json',cand);write(out/'witness.json',witness);write(out/'fleet.json',fleet)
    print(len(cand),len(witness))
if __name__=='__main__':main(new())
