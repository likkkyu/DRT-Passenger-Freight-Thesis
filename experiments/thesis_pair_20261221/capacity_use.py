"""Distance-weighted utilization on trips carrying any passenger. Not pre-existing trips."""
import math, json, tarfile, sys, csv
from audit_pairs import HERE, cases, csv_out
from model import check_sample

def use(case, n, record):
    load=check_sample(case,n)
    coord=[case['depot'],*case['loc']]
    passenger_km=solo_km=work=overlap_work=solo_work=0.
    distance=partial=both=0.
    h=f=prev=has_pax=count=0
    for a in record['actions']:
        if a==2*n+1:
            assert not prev
            continue
        d=10*math.dist(coord[prev],coord[a])
        distance+=d
        partial+=f*d
        if h:
            both+=f*d
        prev=a
        if a==0:
            assert not h and not f
            if has_pax:
                count+=1
                passenger_km+=distance
                work+=partial
                overlap_work+=both
            else:
                solo_km+=distance
                solo_work+=partial
            distance=partial=both=0.
            has_pax=0
        else:
            p,c=load[(a-1)%n]
            sign=1 if a<=n else -1
            h+=sign*p
            f+=sign*c
            assert 0<=h<=15 and 0<=f<=20
            has_pax|=int(h>0)
    assert math.isclose(passenger_km+solo_km,record['km'],abs_tol=1e-7)
    assert 0<=overlap_work<=work<=20*passenger_km and 0<=solo_work<=20*solo_km
    return dict(trips_with_pax=count,km_on_trips_with_pax=passenger_km,cargo_unit_km_on_trips_with_pax=work,
                simultaneous_cargo_unit_km=overlap_work,pure_cargo_km=solo_km,pure_cargo_unit_km=solo_work)

def ratios(d):
    den=20*d['km_on_trips_with_pax']
    return dict(utilization_pct=100*d['cargo_unit_km_on_trips_with_pax']/den,
                simultaneous_pct=100*d['simultaneous_cargo_unit_km']/den)

def main(tag):
    out=HERE/tag
    rows=[]
    totals=[]
    with (out/'sharing.csv').open(encoding='utf-8-sig') as f:
        lookup={(r['case'],r['model']):int(r['pax_only_trips'])+int(r['mixed_trips']) for r in csv.DictReader(f)}
    with tarfile.open(HERE/f'snapshot_{tag}.tar.gz') as z:
        for n,labels in [(100,['e10','e9']),(200,['e6','e7'])]:
            data=cases(HERE/f'n{n}_samples.pt')
            for label in labels+(['NN','TW'] if tag=='final' else []):
                group=[]
                for i,x in enumerate(data):
                    rec,=json.load(z.extractfile(f'pairs/n{n}/{label}_{i:02d}.json'))['rows']
                    values=use(x,n,rec)
                    assert values['trips_with_pax']==lookup[rec['id'],label]
                    rows.append(dict(n=n,i=i,model=label,case=rec['id'],**values,**ratios(values)))
                    group.append(values)
                sums={k:sum(r[k] for r in group) for k in group[0]}
                totals.append(dict(n=n,model=label,**sums,**ratios(sums)))
    csv_out(out/'capacity_use.csv',rows)
    csv_out(out/'capacity_totals.csv',totals)

if __name__=='__main__':
    main(sys.argv[1])
