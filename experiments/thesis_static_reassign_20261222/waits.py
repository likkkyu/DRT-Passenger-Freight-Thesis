"""Counterfactual schedule: allow waiting at a donor after removing one pair.
Keep original times for every remaining stop. This is outside the native decoder."""
from transfer import *
import transfer
from complete import Last
def elapsed(r,path,old):
    n=r.n;x=r.x;u=0;t=r.dep;km=e=0.;pax=kg=0;on=set()
    ride=collections.Counter();active=set()
    for a in (*path,0):
        dt=r.d(u,a);km+=dt*25;e+=dt*25*.18*(1+(65*pax+kg)/10000)
        arr=t+dt
        if not a:break
        k=a if a<=n else a-n
        start=old[a]
        assert start>=max(arr,x['time_windows'][a-1][0])-EPS
        for p in active:ride[p]+=60*max(0.,start-arr)
        if a<=n:
            assert start<=x['time_windows'][a-1][1]+EPS;on.add(k)
            if x['node_type'][a-1]:active.add(k)
        else:
            on.remove(k)
            if x['node_type'][a-1]:
                active.remove(k)
                assert start-old[k]-.05<=min(r.d(k,a)+.5,70/60)+EPS
            else:assert max(0.,start-x['time_windows'][a-1][1])*60<=r.l[a]+1e-8
        pax+=round(x['demand_passenger'][a-1]*15);kg+=r.units[a]
        assert len(on)<=6 and 0<=pax<=15 and 0<=kg<=20
        u=a;t=start+.05
    assert not on and not active and arr<=min(r.ret,16,r.dep+3)+EPS and len(path)>=8
    return km,e,ride,arr

def compare_wait(meta,b,rs):
    n=meta['n'];x=rs[0].x;edges=[{},{}];count=collections.Counter()
    for j,r in enumerate(rs):
        if len(r.r)==8 or not any(r.l.values()):continue
        original=elapsed(r,r.r,r.t)[2]
        for a,late in r.l.items():
            if not late:continue
            k=a-n
            p=r.remove(k)
            km,e,ride,end=elapsed(r,p,r.t)
            excess=[ride[u]-v for u,v in original.items()]
            assert min(excess,default=0.)>=-1e-8
            peak=max(excess,default=0.)
            count['eligible']+=1;possible=cheap=False
            for h,z in enumerate(rs):
                if h==j or not z.mixed:continue
                for u,v,pk,dl,op,shared in z.insert(k):
                    if op or pk>r.t[k]+EPS or dl>x['time_windows'][a-1][1]:continue
                    possible=True;path=z.build(k,u,v)
                    d,t,km2,e2,st,l=trace(x,n,path)
                    assert d==z.dep and t<=z.ret+EPS and all(z.t[y]==st[y]for y in z.r)
                    assert l[a]==0 and st[k]<=r.t[k]+EPS
                    assert encounters(x,n,path)==encounters(x,n,z.r)
                    assert len(path)>=8 and all(z.count[g]<6 and z.kg[g]+r.units[k]<=20 for g in range(u,v+1))
                    dk=km+km2-r.km-z.km;de=e+e2-r.e-z.e
                    if dk>1e-9 or de>1e-9:continue
                    cheap=True
                    key=tuple(sorted((j,h)))
                    event=dict(src=j+1,dst=h+1,k=k,pickup=pk,drop=dl,late=late,km=dk,e=de,passengers=sum(v>1e-8 for v in excess),
                               peak=peak,extra=sum(excess),receiver=path,donor=p,preserve=[r.t[vv]for vv in p])
                    for i in range(2):
                        if i==0 and peak>1e-8:continue
                        if key not in edges[i] or (event['extra'],dk)<(edges[i][key]['extra'],edges[i][key]['km']):edges[i][key]=event
            count['host']+=possible;count['cost']+=cheap
    for i,group in enumerate(edges):
        g=nx.Graph()
        for pair,ev in sorted(group.items()):
            g.add_edge(*pair,weight=-round(ev['extra']*1e6))
        matching=nx.max_weight_matching(g,maxcardinality=True)
        changes=[group[tuple(sorted(pair))] for pair in sorted(matching)]
        ids=[v for z in changes for v in (z['src'],z['dst'])]
        assert len(set(ids))==len(ids)
        fixed=dict(**meta,rule='any_wait' if i else 'no_extra_onboard',
                   prior=b['audit']['ontime_cargo'],eligible=count['eligible'],host=count['host'],cost=count['cost'],
                   count=len(changes),passengers=sum(z['passengers']for z in changes),
                   extra=sum(z['extra']for z in changes),max_extra=max([0]+[z['peak']for z in changes]),
                   km=sum(z['km']for z in changes),energy=sum(z['e']for z in changes),minutes=sum(z['late']for z in changes))
        yield fixed,changes

def main(out):
    data=[];s=Source()
    def both():
        yield from prior(s)
        transfer.PREV=D/'add_a'
        yield from prior(Last())
    with gzip.open(out/'proof.jsonl.gz','xt')as dest:
        for meta,b,rs,_ in both():
            for row,edits in compare_wait(meta,b,rs):
                if edits:print(json.dumps(dict(**row,base=b['audit']['plan_sha'],changes=edits),separators=(',',':')),file=dest)
                data.append(row)
            if len(data)%2000==0:print(len(data),flush=True)
    table(out/'paired.csv',data);print(len(data))
if __name__=='__main__':main(fresh())
