"""Independently classify every development order, including those both declined."""
from source import *
import itertools
def label(x,n,seq):
    xy=[x['depot']]+x['loc'];w=x['time_windows']
    result={k:'reject' for k in range(1,n+1) if not x['node_type'][k-1]}
    for r in split(seq,n):
        if not r:continue
        onboard=[0];d=[0.];arrivals={};prev=0
        t=max(10.,w[r[0]-1][0]-math.dist(xy[0],xy[r[0]])*.4)
        for a in r:
            leg=math.dist(xy[a],xy[prev])
            d.append(leg)
            onboard.append(onboard[-1]+round(15*x['demand_passenger'][a-1]))
            arrivals[a]=t+leg*10/25
            t=max(w[a-1][0],arrivals[a])+.05
            prev=a
        for k in r:
            if k not in result:continue
            i=r.index(k);j=r.index(k+n)
            assert i<j
            leg=any(onboard[l+1]>0 and d[l+2]>0 for l in range(i,j))
            typ='joint' if leg else 'apart' if max(onboard)>0 else 'pure'
            result[k]=typ+('_ok' if arrivals[k+n]<=w[k+n-1][1]else '_late')
    return result

def build(out):
    flows=rows(D/'types_c/flows.csv')
    prior={(int(r['n']),int(r['i']),int(r['k'])):(r['previous'],r['candidate']) for r in flows if r['stage']=='before'}
    stats={(int(r['n']),r['model']):r for r in rows(PAIR/'final/summary.csv')}
    allrows=[];totals=[];groups=[];cross=[]
    with tarfile.open(PAIR/'snapshot_final.tar.gz') as z:
        members={m.name:m for m in z}
        for n,a,b in [(100,'e9','e10'),(200,'e6','e7')]:
            counts=collections.Counter()
            for i,x in enumerate(samples(PAIR/f'n{n}_samples.pt')):
                def read(m):
                    raw,=json.load(z.extractfile(members[f'pairs/n{n}/{m}_{i:02d}.json']))['rows']
                    return label(x,n,raw['actions'])
                p=read(a);q=read(b)
                assert p.keys()==q.keys()
                for k in p:
                    assert (p[k],q[k])==prior.pop((n,i,k),('reject','reject'))
                    counts[p[k],q[k]]+=1
                    allrows.append(dict(n=n,i=i,k=k,previous=p[k],candidate=q[k]))
            assert sum(counts.values())==int(stats[n,a]['cargo_requests'])==int(stats[n,b]['cargo_requests'])
            ok=lambda x:x.endswith('_ok')
            cat=lambda x:'pure' if x=='pure_ok' else 'mixed' if ok(x)else 'other'
            for (u,v),cnt in sorted(counts.items()):cross.append(dict(n=n,old=u,new=v,count=cnt))
            def num(f):return sum(v for (x,y),v in counts.items()if f(x,y))
            for group in ['mixed','pure']:
                before=num(lambda x,y:cat(x)==group);after=num(lambda x,y:cat(y)==group)
                plus=num(lambda x,y:not ok(x) and cat(y)==group)
                minus=num(lambda x,y:cat(x)==group and not ok(y))
                enter=num(lambda x,y:ok(x) and cat(x)!=group and cat(y)==group)
                leave=num(lambda x,y:ok(y) and cat(y)!=group and cat(x)==group)
                assert after-before==plus-minus+enter-leave
                groups.append(dict(n=n,group=group,before=before,after=after,gained=plus,lost=minus,
                                   transfer_in=enter,transfer_out=leave,net=after-before))
            both=num(lambda x,y:ok(x) and ok(y))
            gain=num(lambda x,y:not ok(x)and ok(y));loss=num(lambda x,y:ok(x) and not ok(y))
            assert both+gain==int(stats[n,b]['ontime_cargo']) and both+loss==int(stats[n,a]['ontime_cargo'])
            totals.append(dict(n=n,a=a,b=b,both=both,gain=gain,loss=loss,no_service=counts['reject','reject']))
    assert not prior
    for file,v in [('orders',allrows),('groups',groups),('totals',totals),('flow',cross)]:
        table(out/(file+'.csv'),v)
    print(groups)
if __name__=='__main__':build(fresh())
