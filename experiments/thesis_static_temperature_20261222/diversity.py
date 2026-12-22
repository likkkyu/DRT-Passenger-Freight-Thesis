"""Replay the generator. Use immutable order bytes to distinguish exact clones from decoding collisions."""
from paths import *
from array import array
def one(r,z):
    n=r['n'];ga=r['method']=='GA';rng=random.Random(r['seed'])
    flags=[];uniform=rng.random
    def watch():
        v=uniform();flags.append(v<.2);return v
    if ga:rng.random=watch
    known={};routes=set();c=collections.Counter();best=[];uniq=[];times=[];elite=None;pop=[];gens=[]
    def score(p):
        nonlocal elite,pop
        j=len(best)
        if j==len(z):return None
        if not j:assert digest(p)==r['init_sha']
        t,v,m,h=z[j]
        key=array('H',p).tobytes()
        repeat=key in known;old=h in routes
        if repeat:assert known[key]==(h,m,v)
        known[key]=(h,m,v)
        routes.add(h)
        c['repeat_order']+=repeat;c['other_order_same_route']+=int(old and not repeat)
        best.append(max(m,best[-1] if j else 0));times.append(t)
        if not old:uniq.append(j)
        if ga:
            if j>=8:
                assert len(flags)==j-7
                label='mut'if flags[-1]else 'cross'
                c[label]+=1;c[label+'_new']+=int(not old)
                c[label+'_repeat']+=repeat;c[label+'_better']+=int(m>best[j-1])
            pop.append((v,key,h))
            if len(pop)==8:
                elite=min(pop,key=lambda item:item[0])
                gens.append((len(set(k for _,k,_ in pop)),len(set(q for _,_,q in pop))))
                pop=[elite]
        return v
    stats=ex.pilot.search(r['method'],n,rng,r['init_seed'],score)
    assert stats==r['stats'] and len(best)==len(z) and best[-1]==r['best']['audit']['total']
    assert len(routes)+c['repeat_order']+c['other_order_same_route']==len(best)
    if ga:assert len(gens)==stats['generations']+1 and len(flags)==len(z)-7
    fields='repeat_order other_order_same_route mut mut_new mut_repeat mut_better cross cross_new cross_repeat cross_better'.split()
    row=dict(**header(r),count=len(z),route=len(routes),order=len(known),**{k:c[k] for k in fields},
        generations=stats['generations'],final_orders=gens[-1][0]if ga else '',final_routes=gens[-1][1]if ga else '',
        ever_same=int(any(v==1 for k,v in gens))if ga else '',first_max=best.index(best[-1])+1,first8=len({p[3]for p in z[:8]}))
    return row,dict(d=r['device'],init=z[0][1:],best=best,uniq=uniq,t=times)
def main(out):
    records=[];groups=collections.defaultdict(dict);lower={};pairs=[]
    assert ex.pilot.MUTATION==.2
    for r in source():
        n,i,m,j=(r[k]for k in ('n','i','method','repeat'))
        row,trace=one(r,eligible(r))
        lower[n]=min(lower.get(n,10**9),row['count'])
        records.append(row)
        groups[n,i,j][m]=trace
    assert len(groups)==4000
    table(out/'diversity.csv',records)
    for (n,i,j),g in sorted(groups.items()):
        a,b=g['GA'],g['SA'];assert a['init']==b['init']
        k=min(len(a['best']),len(b['best']))
        u=min(len(a['uniq']),len(b['uniq']))
        for arm,x,y in [('initial',1,1),('eight',8,8),('allmin',lower[n],lower[n]),('paired',k,k),
                    ('distinct',a['uniq'][u-1]+1,b['uniq'][u-1]+1),('deadline',len(a['best']),len(b['best']))]:
            v,w=a['best'][x-1],b['best'][y-1]
            pairs.append(dict(n=n,i=i,repeat=j,arm=arm,devGA=a['d'],devSA=b['d'],ga=x,sa=y,
                ga_time=a['t'][x-1]*1e-9,sa_time=b['t'][y-1]*1e-9,GA=v,SA=w,gap=v-w))
    table(out/'paired.csv',pairs);print(len(records),len(pairs),lower)
if __name__=='__main__':main(fresh())
