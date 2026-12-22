"""Upper bounds for the non-rejection component, clean completed solutions only."""
from increment import *
from model import cargo_fee, check_sample

def bounds(folder):
    inv=Inputs(folder/'inputs.json')
    configs=inv.read(F/'index.json')['config']
    out=[]
    values=rows(folder/'runs.csv')
    for n in SIZES:
        p=inv.read(ROOT/configs[str(n)])['profile']
        path=F/f'n{n}.jsonl.gz'
        inv.verify(path)
        spec=Scenario(n,p['num_vehicles'])
        e,l,t=spec.limits()
        check(t==(n+5)//6 and e>=0 and l==360*n,'scenario')
        def ceiling(minutes):
            return e/p['energy_cost_raw']+2.5*cargo_fee(minutes)/p['cargo_delay_cost_raw']+60*t/p['vehicle_cost_norm']
        limits={}
        with gzip.open(path,'rt') as f:
            for x in map(json.loads,f):
                i=x['i']
                if i<0:continue
                s=x['sample']
                check(i not in limits and digest(s)==x['scenario'],'identity')
                loads=check_sample(s,n)
                # Ignoring travel, service and order rejection makes this an outer bound.
                latest=sum(60*(16-s['time_windows'][k+n][1]) for k,(_,freight) in enumerate(loads) if freight)
                check(0<=latest<=l,'time bound')
                limits[i]=ceiling(latest)
        check(set(limits)==set(range(200)),'sample')
        R=[r for r in values if int(r['n'])==n]
        secondary=[float(r['J'])-575*(n-int(r['total'])) for r in R]
        check(all(-1.e-7<=v<=limits[int(r['i'])]+1.e-7 for r,v in zip(R,secondary)),'observed')
        check(max(limits.values())<=ceiling(l)+1e-7 and ceiling(l)<382,'dominance')
        out.append(dict(n=n,trips=t,energy_max=e,cargo_minute_max=l,
                       energy_term=e/p['energy_cost_raw'],cargo_term=2.5*cargo_fee(l)/p['cargo_delay_cost_raw'],
                       trip_term=60*t/p['vehicle_cost_norm'],upper=ceiling(l),frozen_upper=max(limits.values()),
                       min_margin=575-ceiling(l),runs=len(R),observed_max=max(secondary)))
    table(folder/'bounds.csv',out)
if __name__=='__main__':bounds(HERE/sys.argv[1])
