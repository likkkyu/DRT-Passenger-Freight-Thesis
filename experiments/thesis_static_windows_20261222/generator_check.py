from score import *
from dataio import F,digest
def main(out):
    freeze()
    arc=Archive(C/'closed')
    saved={(int(r['n']),int(r['i'])):r for r in rows(D/'replay_a/periods.csv')}
    check(len(saved)==804,'generation')
    stats=[]
    maps=[]
    for n in (25,50,100,200):
        path=F/f'n{n}.jsonl.gz'
        arc.inv.verify(path)
        with gzip.open(path,'rt') as f:
            for row in map(json.loads,f):
                i=row['i']
                r=saved.pop((n,i))
                x=row['sample']
                check(r['scenario']==row['scenario']==digest(x) and int(r['seed'])==row['data_seed'] and int(r['pos'])==row['within_batch'],'data')
                if i<0:continue
                for k,label in enumerate(r['draws']):
                    pickup,upper=x['time_windows'][k]
                    dle,due=x['time_windows'][k+n]
                    typ='pax' if x['node_type'][k] else 'cargo'
                    begin,end=((10,11.5),(11.5,13.5),(12.5,14.5))[int(label)]
                    dt=math.dist(x['loc'][k],x['loc'][k+n])*24
                    start_min=10+math.dist(x['depot'],x['loc'][k])*.4
                    check(max(start_min,begin)-1e-6<=pickup<=end+1.e-6 and abs(upper-pickup-1)<1e-6,'pickup')
                    gap=max(abs(dle*60-min(960,pickup*60+3+dt)),abs(due*60-min(960,upper*60+3+dt+60)))
                    check(gap<.00022,'formula',n,i,k,gap)
                    # Conservative passenger delivery margin incorporating final service and return.
                    back=math.dist(x['depot'],x['loc'][k+n])*24
                    last=min(upper*60+3+min(dt+30,70),960-3-back)
                    clock=int(pickup>=12)+int(pickup>=14)
                    observed=int(due==16)
                    stats.append(dict(n=n,i=i,kind=typ,order=k+1,bucket=int(label),clock=clock,
                        pickup=pickup*60,width=(due-dle)*60,due=due*60,clip=observed,
                        pickup_extra=60*(due-upper)-3-dt,pax_min_slack=(due*60-last if typ=='pax' else ''),
                        accuracy=gap,service_end_trivial=int(due*60>=960-3-back),
                        early_gap=60*(pickup-start_min)))
    check(not saved and len(stats)==75000,'size')
    table(out/'orders.csv',stats)
    for n in (0,25,50,100,200):
        for kind in ('pax','cargo'):
            g=[r for r in stats if (not n or r['n']==n) and r['kind']==kind]
            c=Counter((r['bucket'],r['clock']) for r in g)
            maps.append(dict(n=n,kind=kind,orders=len(g),**{'draw'+str(j):sum(r['bucket']==j for r in g) for j in range(3)},
                 **{'clock'+str(j):sum(r['clock']==j for r in g) for j in range(3)},
                 **{'transition'+str(j)+str(t):c[j,t] for j in range(3) for t in range(3)},
                 mismatch=sum(r['bucket']!=r['clock'] for r in g),
                 clipped=sum(r['clip'] for r in g),trivial=sum(r['service_end_trivial'] for r in g),
                 min_width=min(r['width'] for r in g),mean_width=fmean(r['width'] for r in g),max_error=max(r['accuracy'] for r in g),
                 max_start=max(r['pickup'] for r in g),min_start=min(r['pickup'] for r in g),
                 no_extra_at_upper=sum(r['pickup_extra']<0 for r in g),
                 slack_lb=min(r['pax_min_slack'] for r in g) if kind=='pax' else ''))
    table(out/'distributions.csv',maps)
    print(len(stats),max(r['accuracy'] for r in stats))
if __name__=='__main__':main(output(sys.argv[1]))
