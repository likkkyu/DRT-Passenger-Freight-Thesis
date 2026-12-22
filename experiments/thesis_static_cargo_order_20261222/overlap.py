"""Which cargo orders became timely on mixed trips? Require a positive-length joint leg."""
from local import *
from review import encounters
def joint(x,n,p):
    xy=[x['depot']]+x['loc'];prev=0;active={};pax=0
    share={};moves=collections.Counter();ops=collections.Counter()
    for a in p:
        d=math.dist(xy[prev],xy[a])*10
        if pax and d>0:
            for k in active:share[k]=share.get(k,0)+d
        if x['node_type'][a-1]:
            pax+=round(x['demand_passenger'][a-1]*15)
        elif a<=n:active[a]=1
        else:active.pop(a-n)
        prev=a
    assert not active and pax==0
    return share
def main(out):
    with gzip.open(D/'more_a/guarded.jsonl.gz','rt')as stream:
        edits={tuple(x['ref']):x for x in map(json.loads,stream)if x['flag']==3 and x['ref'][-1]=='early'}
    names=('batch','n','i','model','rep','mode')
    key=lambda z:tuple(str(z[k])for k in names)
    refs={key(z):int(z['both']) for z in rows(D/'more_a/guarded.csv') if z['mode']=='early'}
    assert set(edits)=={k for k,v in refs.items()if v}
    data=[];proof=[];s=Source()
    for batch,n,i,x,plans in s.cases():
        for (m,j),b in plans.items():
            a=dict(batch=batch,n=n,i=i,model=m,rep=j,mode='early')
            goal=refs.pop(key(a))
            row=dict(**a,prior=b['audit']['ontime_cargo'],gain=goal,co=b['audit']['co_count'],co_km=b['audit']['co_km'],
                     late_mixed=0,late_joint=0,mixed=0,new_joint=0,was_joint=0,joint_both=0,co_change=0,co_km_change=0.,
                     late_saved=0.,km_saved=0.,energy_saved=0.,earlier_pick=0,same_pick=0)
            trip=0;seq=[];got=0
            z=edits.pop(key(a),{})
            changes={t:(tuple(p),g) for t,p,g in z.get('mods',[])}
            for before in split(b['actions'],n):
                if not before:
                    seq.append(2*n+1);continue
                trip+=1
                mix=any(x['node_type'][v-1]for v in before)
                base=trace(x,n,before);old=joint(x,n,before)
                for drop,delay in base[-1].items():
                    if delay>0:
                        row['late_mixed']+=int(mix);row['late_joint']+=int(drop-n in old)
                after,g=changes.pop(trip,(before,0));seq.extend((*after,0))
                if not g:continue
                trial=trace(x,n,after);curr=joint(x,n,after)
                assert check(x,n,before,base,after,0)+g==sum(v>0 for v in base[-1].values())
                assert all(trial[4][v]<=base[4][v]+1e-12 for v in before)
                enc0,enc1=encounters(x,n,before),encounters(x,n,after)
                assert all(enc1[k]<=v for k,v in enc0.items())
                for drop,t in trial[-1].items():
                    k=drop-n
                    if t>0 or base[-1][drop]==0:continue
                    got+=1;row['mixed']+=int(mix);row['was_joint']+=int(k in old)
                    row['new_joint']+=int(k in curr);row['joint_both']+=int(k in old and k in curr)
                    row['earlier_pick' if trial[4][k]<base[4][k]-1e-12 else 'same_pick']+=1
                    if m=='DRL' or batch=='dev':
                        proof.append(dict(**a,trip=trip,k=k,mix=int(mix),before_km=old.get(k,0),after_km=curr.get(k,0),
                            pickup0=base[4][k],pickup1=trial[4][k],drop0=base[4][drop],drop1=trial[4][drop],deadline=x['time_windows'][drop-1][1],
                            before=' '.join(map(str,before)),after=' '.join(map(str,after))))
            assert not changes and got==goal
            if goal:
                a2=verify_both(x,n,seq,s.profiles[n])[0]
                assert a2['plan_sha']==z['sha'] and a2['ontime_cargo']==row['prior']+goal
                for outcol,k in [('late_saved','cargo_late_min'),('km_saved','km'),('energy_saved','energy')]:
                    row[outcol]=b['audit'][k]-a2[k];assert row[outcol]>=-1e-7
                row['co_change']=a2['co_count']-row['co']
                row['co_km_change']=a2['co_km']-row['co_km']
            data.append(row)
    assert not refs and not edits
    table(out/'records.csv',data);table(out/'examples.csv',proof)
if __name__=='__main__':main(fresh())
