"""Matched passenger outcome diagnostics. No assumed appointment baseline."""
from audit_pairs import HERE, cases, csv_out
import math,tarfile,json
from statistics import mean


def schedule(x, row, n):
    coords=[x['depot']]+x['loc']
    tw=x['time_windows']
    onboard={}
    rides={}
    u=0
    for v in row['actions']:
        if v==2*n+1:
            continue
        if v==0:
            assert not onboard
            u=v
            continue
        travel=10*math.dist(coords[u],coords[v])/25.
        if u==0:
            t=max(10,tw[v-1][0]-travel)
        start=max(t+travel,tw[v-1][0])
        t=start+.05
        if x['node_type'][v-1]:
            if v<=n:
                onboard[v]=start
            else:
                i=v-n
                pickup=onboard.pop(i)
                ride=(start-pickup-.05)*60
                assert abs(ride-row['ride_minutes'][str(i)])<1e-7
                rides[i]=(pickup*60,ride,start*60)
        u=v
    assert len(rides)==row['pax']
    return rides


def main():
    results=[]
    with tarfile.open(HERE/'snapshot_models.tar.gz') as z:
        for n,ref,alt in [(100,10,9),(200,6,7)]:
            pairs=[]
            counts=[0,0,0]
            for i,x in enumerate(cases(HERE/f'n{n}_samples.pt')):
                def read(e):
                    r=json.load(z.extractfile(f'pairs/n{n}/e{e}_{i:02d}.json'))['rows'][0]
                    return schedule(x,r,n)
                a,b=read(ref),read(alt)
                def people(ids):
                    return sum(round(x['demand_passenger'][k-1]*15) for k in ids)
                counts[0]+=people(a)
                counts[1]+=people(b)
                counts[2]+=people(j+1 for j in range(n))
                for j in a.keys()&b.keys():
                    pairs.append([y-x for x,y in zip(a[j],b[j])])
            for k,field in enumerate(['pickup','ride','dropoff']):
                vals=sorted(v[k] for v in pairs)
                results.append(dict(n=n,alternative=alt,reference=ref,measure=field,common_orders=len(vals),
                                people_requested=counts[2],people_ref=counts[0],people_alt=counts[1],
                                mean_change_min=mean(vals),p95_change_min=vals[math.ceil(len(vals)*.95)-1],
                                longer_than_5=sum(v>5+1e-8 for v in vals),shorter_than_minus5=sum(v< -5-1e-8 for v in vals)))
    csv_out(HERE/'models/passengers.csv',results)

if __name__=='__main__':main()
