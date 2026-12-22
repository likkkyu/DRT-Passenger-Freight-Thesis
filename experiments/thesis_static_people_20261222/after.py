"""Check paired ride differences again after per-trip optimization."""
from verify import *
import numpy as np,pandas as pd
def main(out,formal,traces,checks,original):
    out.mkdir();report=[]
    g=pd.read_csv(traces/'gains.csv')
    v=pd.read_csv(checks/'details.csv')
    df=g.merge(v,on=['n','i','m','j'],validate='1:1')
    assert len(df)==8800 and df.cut.sum()==0
    keys=['n','m']
    q=df.groupby(keys).sum(numeric_only=True).reset_index()
    for m in '01':
        q['per_person'+m]=q['save'+m]/q.persons
        q['net_joint'+m]=q['gain_joint'+m]-q['lost_joint'+m]
    q.to_csv(out/'method.csv',index=False)
    with gzip.open(traces/'changes.jsonl.gz')as changes,gzip.open(formal/'persons.jsonl.gz')as records:
        for s,runs in source():
            per={}
            for tag,trips in runs.items():
                key,updated=json.loads(next(changes));assert tuple(key)==tag
                key,r=json.loads(next(records));assert key[0]=='formal' and tuple(key[1:])==tag
                n,i,m,j=tag
                values={int(o):[a['ride']]*3 for o,a in r.items()}
                for ix,plans in updated.items():
                    ref=check(s,trips[int(ix)])
                    for mode,seq in enumerate(plans,1):
                        if seq:
                            new=check(s,seq,ref)
                            for ident,ride in new['members'].items():values[ident][mode]=ride
                per[m,j]=values
            a=per['DRL',0]
            for m in ('GA','SA'):
                for rep in range(5):
                    b=per[m,rep];persons=0
                    delta=[0.]*3
                    for k in a.keys()&b.keys():
                        unit=round(s['demand_passenger'][k-1]*15)
                        persons+=unit
                        for j in range(3):delta[j]+=unit*(a[k][j]-b[k][j])
                    report.append(dict(n=n,i=i,m=m,rep=rep,persons=persons,before=delta[0],fixed=delta[1],free=delta[2]))
        assert next(changes,None)is None and next(records,None)is None
    rec=pd.DataFrame(report)
    prev=pd.read_csv(original/'pairs.csv').query("pool=='formal'").rename(columns={'second':'m'})
    match=rec.merge(prev,on=['n','i','m','rep'],validate='1:1')
    assert len(match)==8000 and (match.common==match.persons).all() and (match.ride+match.before).abs().max()<1e-7
    rec.to_csv(out/'matched.csv',index=False)
    by=rec.groupby(['n','i','m']).sum(numeric_only=True).reset_index()
    tab=[]
    for (n,m),b in by.groupby(['n','m']):
        for name in ['before','fixed','free']:
            x=(b[name]/b.persons).to_numpy()
            assert len(x)==200
            boot=np.random.default_rng(261222810+n).integers(0,200,(10000,200))
            l,h=np.quantile(x[boot].mean(axis=1),[.025,.975])
            tab.append(dict(n=n,m=m,mode=name,avg=x.mean(),low=l,high=h,drl_longer=(x>1e-7).sum()))
    table(out/'contrast.csv',tab)
if __name__=='__main__':main(*(P/z for z in sys.argv[1:]))

