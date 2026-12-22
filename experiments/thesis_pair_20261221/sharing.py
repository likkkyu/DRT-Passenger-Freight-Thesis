"""Post-hoc cargo use of routes with passengers. No inference of original services."""
from audit_pairs import HERE, cases, csv_out
from inspect_trips import cargo
import json, tarfile, sys
from collections import Counter

def classify(case, n, rec):
    actions=rec['actions']
    delivered, punctual=cargo(case,actions,n)
    people=set(map(int,rec['ride_minutes']))
    assert len(people)==rec['pax'] and len(delivered)==rec['cargo']
    assert len(punctual)==rec['cargo_ontime'] and people.isdisjoint(delivered)
    points=[case['depot'],*case['loc']]
    aboard=set()
    picked=set()
    overlap=set()
    mixed=set()
    types=Counter()
    previous=0
    for a in actions:
        if a==2*n+1:
            assert not aboard and not previous
            continue
        if points[a]!=points[previous] and aboard & people:
            overlap.update(aboard & delivered)
        previous=a
        if a==0:
            assert not aboard
            if picked:
                has_pax=bool(picked & people)
                has_cargo=bool(picked & delivered)
                assert picked <= people | delivered
                if has_pax and has_cargo:
                    mixed.update(picked & delivered)
                    types['mixed']+=1
                else:
                    types['pax_only' if has_pax else 'cargo_only']+=1
                picked.clear()
        elif a<=n:
            picked.add(a)
            aboard.add(a)
        else:
            aboard.remove(a-n)
    assert not picked and not aboard and overlap<=mixed<=delivered and sum(types.values())==rec['trips']
    out={k+'_trips':types[k] for k in ('pax_only','mixed','cargo_only')}
    for key,orders in [('overlap',overlap),('sequential',mixed-overlap),('pure',delivered-mixed)]:
        out[key+'_cargo']=len(orders)
        out[key+'_ontime']=len(orders & punctual)
    assert sum(out[k+'_ontime'] for k in ('overlap','sequential','pure'))==rec['cargo_ontime']
    return out

def main(tag):
    rows=[]
    totals=[]
    with tarfile.open(HERE/f'snapshot_{tag}.tar.gz') as z:
        for n,labels in [(100,['e10','e9']),(200,['e6','e7'])]:
            data=cases(HERE/f'n{n}_samples.pt')
            for label in labels+(['NN','TW'] if tag=='final' else []):
                agg=Counter()
                for i,x in enumerate(data):
                    rec,=json.load(z.extractfile(f'pairs/n{n}/{label}_{i:02d}.json'))['rows']
                    counts=classify(x,n,rec)
                    rows.append(dict(n=n,i=i,model=label,case=rec['id'],**counts))
                    agg.update(counts)
                totals.append(dict(n=n,model=label,**agg))
    csv_out(HERE/tag/'sharing.csv',rows)
    csv_out(HERE/tag/'sharing_totals.csv',totals)

if __name__=='__main__':
    main(sys.argv[1])
