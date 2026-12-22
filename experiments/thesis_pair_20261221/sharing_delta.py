"""Exploratory paired differences on cargo by trip type, in orders or trips per case."""
import csv,random,sys
from audit_pairs import HERE,csv_out

def main(tag):
    with (HERE/tag/'sharing.csv').open(encoding='utf-8-sig') as f:
        rows=list(csv.DictReader(f))
    table=[]
    for n,ref,alt in [('100','e10','e9'),('200','e6','e7')]:
        def get(label):
            result=[]
            for row in rows:
                if row['n']!=n or row['model']!=label:
                    continue
                k={a:int(b) for a,b in row.items() if a not in ['n','model','case','i']}
                for field in ('cargo','ontime'):
                    k['mixed_'+field]=k['overlap_'+field]+k['sequential_'+field]
                result.append((row['case'],k))
            return result
        baseline=get(ref)
        for label in [alt]+(['NN','TW'] if tag=='final' else []):
            other=get(label)
            assert len(baseline)==len(other)==32 and all(x[0]==y[0] for x,y in zip(baseline,other))
            rng=random.Random(713040002)
            draws=[rng.choices(range(32),k=32) for _ in range(2000)]
            for field in baseline[0][1]:
                d=[b[field]-a[field] for (_,a),(_,b) in zip(baseline,other)]
                dist=sorted(sum(d[i] for i in draw)/32 for draw in draws)
                table.append(dict(n=n,alt=label,ref=ref,field=field,mean=sum(d)/32,
                       lower=dist[int(.025*1999)],upper=dist[int(.975*1999)],
                       negative=sum(x<0 for x in d),positive=sum(x>0 for x in d)))
    csv_out(HERE/tag/'sharing_delta.csv',table)

if __name__=='__main__':
    main(sys.argv[1])
