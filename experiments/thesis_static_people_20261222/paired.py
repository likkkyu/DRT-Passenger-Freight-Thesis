"""All matched comparisons at the request level. Keep batch and scenario as sampling units."""
from people import *
from itertools import groupby
def pairs(pool,n):
    if pool=='formal':
        for j in range(5):
            for m in ('GA','SA'):yield ('DRL',0),(m,j)
    else:
        u,v=('e10','e9') if n==100 else ('e6','e7')
        if pool=='dev32':yield (u,0),(v,0)
        else:
            for a in ('_base','_prune'):yield (u+a,0),(v+a,0)
            for e in (u,v):yield (e+'_base',0),(e+'_prune',0)
def compare(left,right):
    same=left.keys()&right.keys()
    count=lambda d,ids:sum(d[j]['group']for j in ids)
    assert all(left[j]['group']==right[j]['group'] for j in same)
    pop=count(left,same)
    lost=left.keys()-same;gain=right.keys()-same
    z=dict(shared=len(same),common=pop,orders=len(right)-len(left),people=count(right,right)-count(left,left),
        lost_orders=len(lost),gain_orders=len(gain),lost=count(left,lost),gained=count(right,gain))
    for k in fields+['pick','arrival']:
        z[k]=sum(left[j]['group']*(right[j][k]-left[j][k]) for j in same)
    close(z['direct'],0);close(z['ride'],z['drive_extra']+z['service_p']+z['service_f']+z['wait'])
    close(z['ride']+z['pick'],z['arrival'])
    z['residual']=z['ride']-z['projection_delta']
    for sign,name in [(1,'longer'),(-1,'shorter')]:
        z[name]=count(left,[j for j in same if sign*(right[j]['ride']-left[j]['ride'])>5+1e-8])
    return z
def main(out,paths):
    out.mkdir();rows=[];safety=[]
    for path in paths:
        with gzip.open(path/'persons.jsonl.gz')as f:
            for (pool,n,i),records in groupby(map(json.loads,f),lambda z:z[0][:3]):
                d={tuple(key[-2:]):a for key,a in records}
                assert len(d)==dict(formal=11,dev32=2,new12=4)[pool]
                for (m,j),r in d.items():
                    groups=Counter();peak=worst=0.
                    for u in r.values():
                        q=u['group'];groups['people']+=q
                        assert 0<=u['direct']<40 and u['extra']<=30+1e-8
                        for t in [20,25,29]:groups['over'+str(t)]+=q*(u['extra']>t+1e-8)
                        peak=max(peak,u['ride']);worst=max(worst,u['extra'])
                    safety.append(dict(pool=pool,n=n,i=i,method=m,rep=j,peak=peak,worst=worst,people=groups['people'],
                         over20=groups['over20'],over25=groups['over25'],over29=groups['over29']))
                for a,b in pairs(pool,n):
                    runs=compare(d[a],d[b])
                    rows.append(dict(pool=pool,n=n,i=i,first=a[0],second=b[0],rep=b[1],**runs))
        print(path,len(rows),flush=True)
    assert len(rows)==8160 and len(safety)==9024
    table(out/'pairs.csv',rows);table(out/'risk.csv',safety)
if __name__=='__main__':main(P/sys.argv[1],[P/v for v in sys.argv[2:]])
