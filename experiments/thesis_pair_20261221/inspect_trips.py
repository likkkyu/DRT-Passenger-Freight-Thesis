"""Descriptive matched-request decomposition, after observing the aggregate trade-off."""
import sys,tarfile,json,csv
from audit_pairs import cases,HERE
from model import evaluate,Scenario

def cargo(x,seq,n):
    # Verify exact on-time cargo IDs; these have already passed both route checks.
    import math
    coord=[x['depot']]+x['loc']
    tw=x['time_windows']
    at=0
    on=set()
    completed=set()
    for a in seq:
        if a==2*n+1:continue
        if a==0:
            at=0
            continue
        time=10*math.dist(coord[a],coord[at])/25
        if at==0:clock=max(10,tw[a-1][0]-time)
        arrival=clock+time
        if a>n and not x['node_type'][a-1]:
            completed.add(a-n)
            if arrival<=tw[a-1][1]:on.add(a-n)
        clock=max(arrival,tw[a-1][0])+.05
        at=a
    return completed,on

def inspect():
    records=[]
    with tarfile.open(HERE/'snapshot_models.tar.gz') as z:
        for n,r,c in [(100,10,9),(200,6,7)]:
            data=cases(HERE/f'n{n}_samples.pt')
            for i,x in enumerate(data):
                def row(ep):
                    rec=json.load(z.extractfile(f'pairs/n{n}/e{ep}_{i:02d}.json'))['rows'][0]
                    cf,ok=cargo(x,rec['actions'],n)
                    assert len(cf)==rec['cargo'] and len(ok)==rec['cargo_ontime']
                    return rec,{int(j) for j in rec['ride_minutes']},cf,ok
                a,pa,ca,oa=row(r)
                b,pb,cb,ob=row(c)
                assert a['id']==b['id']
                both=ca&cb
                records.append(dict(n=n,case=i,ref=r,alternative=c,delta_trips=b['trips']-a['trips'],
                    delta_pax=len(pb)-len(pa),lost_pax=len(pa-pb),gained_pax=len(pb-pa),
                    lost_ids=' '.join(map(str,sorted(pa-pb))),gained_ids=' '.join(map(str,sorted(pb-pa))),
                    delta_ontime=len(ob)-len(oa),both_cargo=len(both),late_to_ontime=len((ob-oa)&both),
                    ontime_to_late=len((oa-ob)&both),added_ontime=len(ob-ca),lost_ontime=len(oa-cb),
                    delta_km=b['km']-a['km'],delta_kwh=b['energy_kwh']-a['energy_kwh']))
    for n in [100,200]:
        rows=[r for r in records if r['n']==n]
        for title,pred in [('all',lambda k:True),('fewer',lambda k:k<0),('equal',lambda k:k==0),('more',lambda k:k>0)]:
            g=[r for r in rows if pred(r['delta_trips'])]
            print(n,title,len(g),{f:round(sum(r[f] for r in g),3) for f in ('delta_trips','delta_pax','lost_pax','gained_pax',
                  'delta_ontime','both_cargo','late_to_ontime','ontime_to_late','added_ontime','lost_ontime','delta_km','delta_kwh')})
            assert all(r['late_to_ontime']-r['ontime_to_late']+r['added_ontime']-r['lost_ontime']==r['delta_ontime'] for r in g)
    with (HERE/'models/trip_pairs.csv').open('x',encoding='utf-8-sig',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=records[0])
        wr.writeheader()
        wr.writerows(records)
    print([(r['case'],r['lost_ids'],r['gained_ids']) for r in records if r['lost_pax'] and r['n']==200])

if __name__=='__main__':inspect()
