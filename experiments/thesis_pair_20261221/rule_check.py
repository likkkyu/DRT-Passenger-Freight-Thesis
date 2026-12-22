"""Rule diagnostics. Keep exact case-level passenger ID differences and trip size."""
from audit_pairs import HERE,csv_out
import json,tarfile
from collections import Counter

def sizes(r,n):
    trips=[]
    k=0
    for a in r['actions']:
        if 0<a<=n:
            k+=1
        if a==0 and k:
            trips.append(k)
            k=0
    assert not k and min(trips)>=4 and len(trips)==r['trips'] and sum(trips)==r['pax']+r['cargo']
    return trips

def main():
    output=[]
    with tarfile.open(HERE/'snapshot_final.tar.gz') as z:
        for n,labels in [(100,['e10','e9']),(200,['e6','e7'])]:
            for label in labels+['NN','TW']:
                sums=Counter()
                for i in range(32):
                    def load(key):
                        rec,=json.load(z.extractfile(f'pairs/n{n}/{key}_{i:02d}.json'))['rows']
                        return rec
                    ref,r=load(labels[0]),load(label)
                    assert ref['id']==r['id']
                    a,b=[set(map(int,u['ride_minutes'])) for u in (ref,r)]
                    trips=sizes(r,n)
                    stats=dict(lost=len(a-b),gained=len(b-a),different=int(a!=b),
                               cap_hit=int(r['trips']==(n+5)//6),four=trips.count(4),trips=len(trips),
                               completed=sum(trips))
                    output.append(dict(n=n,case=r['id'],i=i,ref=labels[0],model=label,**stats,
                          lost_ids=' '.join(map(str,sorted(a-b))),gained_ids=' '.join(map(str,sorted(b-a)))))
                    sums.update(stats)
                print(n,label,dict(sums),round(sums['completed']/sums['trips'],3))
    csv_out(HERE/'final/rule_check.csv',output)

if __name__=='__main__':
    main()
