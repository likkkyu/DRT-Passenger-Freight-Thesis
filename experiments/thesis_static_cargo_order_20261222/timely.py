from overlap import *
import numpy as np
from summarize import ci
def classify(x,n,seq,allow_zero=False):
    res={}
    for p in split(seq,n):
        if not p:continue
        v=set(joint(x,n,p));tr=trace(x,n,p)
        if allow_zero:
            pax=0;cargo=set()
            for a in p:
                if pax:v.update(cargo)
                if x['node_type'][a-1]:pax+=1 if a<=n else -1
                elif a<=n:cargo.add(a)
                else:cargo.remove(a-n)
        mix=any(x['node_type'][u-1]for u in p)
        for a,t in tr[-1].items():
            i=a-n;assert i not in res
            res[i]=('joint' if i in v else 'apart' if mix else 'pure')+('_late' if t else '_ok')
    return res
def main(out):
    with gzip.open(D/'more_a/guarded.jsonl.gz','rt')as stream:
        edits={tuple(z['ref']):z for z in map(json.loads,stream)if z['flag']==3 and z['ref'][-1]=='early'}
    zeros=[];raw=[];tally=[];flows=[]
    cols=[k+'_'+s for k in ['joint','apart','pure'] for s in ['ok','late']]
    def group(vals):
        cnt=collections.Counter(vals.values())
        d={k:cnt[k] for k in cols}
        return d|dict(timely=sum(d[k]for k in cols if k.endswith('_ok')),joint=d['joint_ok']+d['joint_late'],mixed_ok=d['joint_ok']+d['apart_ok'])
    src=Source()
    for batch,n,i,x,plans in src.cases():
        pool={}
        for (m,j),b in plans.items():
            key=(batch,str(n),str(i),m,str(j),'early')
            v=edits.pop(key,{})
            changes={t:tuple(p)for t,p,g in v.get('mods',[])}
            seq=[];num=0
            for p in split(b['actions'],n):
                if not p:seq.append(2*n+1);continue
                num+=1;seq.extend((*changes.get(num,p),0))
            assert digest(seq)==v.get('sha',b['audit']['plan_sha'])
            orig=classify(x,n,b['actions']);alt=classify(x,n,seq) if changes else orig
            legacy0=classify(x,n,b['actions'],True)
            assert orig.keys()==alt.keys() and group(legacy0)['joint']==b['audit']['co_count'] and group(orig)['timely']==b["audit"]["ontime_cargo"],(key,group(orig),b["audit"]["co_count"],b["audit"]["ontime_cargo"],orig.keys()==alt.keys())
            for stage,r in [('before',orig),('both',alt)]:
                legacy=legacy0 if stage=='before' or not changes else classify(x,n,seq,True)
                assert r.keys()==legacy.keys()
                for k in r:
                    if r[k]==legacy[k]:continue
                    assert r[k].startswith('apart') and legacy[k].startswith('joint')
                    zeros.append(dict(batch=batch,n=n,i=i,model=m,rep=j,k=k,stage=stage,state=r[k]))
                pool[m,j,stage]=r
                raw.append(dict(batch=batch,n=n,i=i,m=m,rep=j,stage=stage,**group(r)))
        comparisons=[('DRL','GA',5),('DRL','SA',5)] if batch=='formal' else [('e10','e9',1)if n==100 else('e7','e6',1)]
        for first,other,N in comparisons:
            for stage in ['before','both']:
                a=pool[first,0,stage];b=[pool[other,j,stage] for j in range(N)]
                ag=group(a);bg=[group(v)for v in b]
                for k in ag:
                    tally.append(dict(batch=batch,n=n,i=i,first=first,other=other,stage=stage,metric=k,
                                      left=ag[k],right=sum(r[k]for r in bg)/N))
                if batch=='dev':
                    for k in sorted(set(a)|set(b[0])):
                        flows.append(dict(n=n,i=i,k=k,stage=stage,previous=b[0].get(k,'reject'),candidate=a.get(k,'reject')))
    assert not edits
    table(out/'zero.csv',zeros);table(out/'types.csv',raw);table(out/'flows.csv',flows)
    import pandas as pd
    z=pd.DataFrame(tally);keys=['batch','n','first','other','stage','metric']
    stats=[]
    for key,v in z.groupby(keys):
        stats.append(dict(zip(keys,key))|dict(left=v.left.mean(),right=v.right.mean(),**ci(v.left-v.right)))
    table(out/'pairs.csv',stats)
if __name__=='__main__':main(fresh())
