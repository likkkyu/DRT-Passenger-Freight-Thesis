from probe import *
from statistics import fmean
from profiles import candidates
from itertools import combinations
def sign(t,eps=1e-7):return int(t>eps)-int(t < -eps)
def enrich(r,p):
    n=int(r['n'])
    a={k:(v if k in ('method','actions_sha256') else float(v)) for k,v in r.items()}
    a['ones']=575*a['rejected']+a['energy']+60*a['n_trips']+2.5*cargo_fee(a['late'])
    a['unit_july']=a['ones']+a['energy_diff']+a['false_ot']
    q=p[n].get('alt256',p[n]['frozen'])
    a['alt']=575*a['rejected']+a['energy']/q['energy_cost_raw']+60*a['n_trips']/q['vehicle_cost_norm']+2.5*cargo_fee(a['late'])/q['cargo_delay_cost_raw']
    a['clock_only']=a['score_ref']+a['false_ot']
    return a
fields='score_ref score_july score_prefix clock_only ones unit_july alt july_J ref_J'.split()
def pair(n,i,m,b,x,y):
    delta={k:fmean(v[k] for v in x)-fmean(v[k] for v in y) for k in fields+['completed','n_trips','late','false_ot']}
    tag=dict(n=n,i=i,first=m,second=b)
    rev={k+'_flip':int(sign(delta[k])*sign(delta['score_ref'])<0) for k in fields[1:]}
    return dict(**tag,**delta,same=int(sign(delta['completed'])==0),**rev)
def main(out):
    p={n:candidates(n) for n in (25,50,100,200)}
    for which in ('dev','formal'):
        data=rows(P/which/'runs.csv')
        meta=json.loads((P/which/'meta.json').read_bytes())
        check(meta['code']==sha(P/'probe.py') and meta['count']==len(data),'inputs')
        runs=defaultdict(list)
        group=defaultdict(lambda:defaultdict(list))
        for row in data:
            n,i,m=int(row['n']),int(row['i']),row['method']
            a=enrich(row,p)
            runs[n,m].append(a)
            group[n,i][m].append(a)
        totals=[]
        for (n,m),v in sorted(runs.items()):
            stats={k:fmean(z[k] for z in v) for k in 'first_km false_ot lag_energy energy_diff score_ref score_july score_prefix width'.split()}
            totals.append(dict(n=n,method=m,records=len(v),**stats,positive_ot=sum(z['false_ot']>0 for z in v),
                width_gt575=sum(z['width']>575 for z in v),observed_gt575=sum(abs(z['july_J']-z['hi_J'])>575 for z in v),
                max_width=max(z['width'] for z in v),max_ordinary_change=max(abs(z['ref_J']-z['rot_J']) for z in v),
                max_error=max(abs(z[k+'_err']) for z in v for k in ('july','hi','prefix','ref','rot'))))
        table(out/(which+'_totals.csv'),totals)
        summary=defaultdict(list)
        repeats=[]
        pairs=[]
        for (n,i),models in sorted(group.items()):
            main='DRL' if which=='formal' else 'e10' if n==100 else 'e7'
            for b,y in sorted(models.items()):
                if b==main:continue
                x=models[main]
                a=pair(n,i,main,b,x,y)
                summary[n,main,b].append(a)
                pairs.append(a)
                if len(y)>1:
                    r=dict(n=n,i=i,method=b)
                    ref=min(y,key=lambda z:z['score_ref'])
                    for k in fields[1:]:
                        best=min(y,key=lambda z:z[k])
                        r[k+'_flip']=int(ref[k]-best[k]>1e-7)
                        r[k+'_worse']=int(ref['completed']>best['completed'])
                    repeats.append(r)
        table(out/(which+'_pairs.csv'),pairs)
        results=[]
        for (n,m,b),v in sorted(summary.items()):
            metrics={}
            for k in fields[1:]:
                metrics[k+'_flip']=sum(a[k+'_flip'] for a in v)
                metrics[k+'_equal']=sum(a[k+'_flip']*a['same'] for a in v)
            results.append(dict(n=n,first=m,second=b,cases=len(v),equal=sum(a['same'] for a in v),**metrics))
        table(out/(which+'_rank.csv'),results)
        if repeats:table(out/'rerank.csv',repeats)
if __name__=='__main__':main(outdir(sys.argv[1]))
