"""Upper bounds on keeping original passenger groups after arbitrary trip relabelling."""
from anchor import *
import numpy as np
from scipy.optimize import linear_sum_assignment
B=D/'anchor_b'
TOL=1e-12
def schedule(x,n,r):
    coords=[x['depot']]+x['loc']
    def drive(a,b):return math.dist(coords[a],coords[b])*10/25
    u=0;t=dep=max(10.,x['time_windows'][r[0]-1][0]-drive(0,r[0]));s={}
    for v in r:
        t=max(t+drive(u,v),x['time_windows'][v-1][0])
        s[v]=t;t+=.05;u=v
    return dep,t+drive(u,0),s
def match(M):
    arr=np.array(M,dtype=int)
    a,b=linear_sum_assignment(arr,maximize=True)
    return int(arr[a,b].sum()),list(zip(a.tolist(),b.tolist()))
def check_subseq(a,b):
    keys=set(a)
    return [k for k in b if k in keys]==list(a)
def verify_orig(n,x,b):
    e=engine(n,x)
    key={k for r in b['original']for k in r if k<=n}
    for t,r in [('pax',b['original']),('full',b['original']+b['extra'])]:
        val=evaluate(x,e.actions(r),Scenario(n,e.k),key)
        assert json.loads(json.dumps(val))==b[t]
def compare(n,i,x,b,tag,v,details):
    result=evaluate(x,v['actions'],Scenario(n,(n+5)//6,tie='ontime'))
    for k,z in result.items():
        if isinstance(z,float):assert math.isclose(z,v[k],abs_tol=1e-7)
        else:assert json.loads(json.dumps(z))==v[k]
    orig=b['original'];new=split_actions(v['actions'],n)
    def assign(rr):
        routes=[];when={};plan={}
        for j,r in enumerate(rr):
            dep,ret,t=schedule(x,n,r);when.update(t)
            p=set(k for k in r if k<=n and x['node_type'][k-1])
            routes.append(p)
            for k in p:
                assert k not in plan
                plan[k]=j
        return routes,plan,when
    old,a,base=assign(orig);cand,bb,current=assign(new)
    assert len(a)==b['pax']['pax'] and len(bb)==v['pax']
    people={k:round(x['demand_passenger'][k-1]*15)for k in a}
    met=set(a)&set(bb)
    def timing(k):
        up=current[k]-base[k];down=current[k+n]-base[k+n]
        return up,down,down-up
    exact={k for k in met if max(map(abs,timing(k)[:2]))<=TOL}
    loose={k for k in met if timing(k)[0]>=-TOL and max(timing(k))<=5/60+TOL}
    assert exact<=loose
    def optimize(fn):return match([[fn(u,g,y,h)for y,h in enumerate(cand)]for u,g in enumerate(old)])
    keep,pairs_=optimize(lambda u,g,y,h:len(g&h))
    wk,_=optimize(lambda u,g,y,h:sum(people[k]for k in g&h))
    km0,_=optimize(lambda u,g,y,h:len(g&h&exact))
    km5,_=optimize(lambda u,g,y,h:len(g&h&loose))
    group,_=optimize(lambda u,g,y,h:int(g<=h))
    order,_=optimize(lambda u,g,y,h:int(g<=h and check_subseq(orig[u],new[y])))
    same,_=optimize(lambda u,g,y,h:int(g<=h and g<=exact and check_subseq(orig[u],new[y])))
    delay5,_=optimize(lambda u,g,y,h:int(g<=h and g<=loose and check_subseq(orig[u],new[y])))
    assert same<=delay5<=order<=group<=len(orig)
    assert km0<=km5<=keep<=len(met)<=len(a)
    assert len(met)==sum(len(old[u]&cand[y])for u in range(len(old))for y in range(len(cand)))
    details.append(dict(n=n,i=i,model=tag,intersections=[[len(g&h)for h in cand]for g in old],
        people=[[sum(people[k]for k in g&h)for h in cand]for g in old],
        one_optimum=pairs_,absent=sorted(set(a)-met),distinct_trips=[sorted({bb[k]for k in g if k in met})for g in old]))
    return dict(n=n,i=i,model=tag,confirmed=len(a),people=sum(people.values()),served=len(bb),absent=len(a)-len(met),
        new=len(bb)-len(met),retained=len(met),max_keep=keep,regroup=len(met)-keep,max_people=wk,
        any_time0=len(exact),any_time5=len(loose),matched0=km0,matched5=km5,old_trips=len(orig),trips=len(new),
        intact=group,ordered=order,exact=same,within5=delay5,all_id=int(len(met)==len(a)),
        all_trip=int(keep==len(a)),all_times=int(same==len(orig)),cargo=v['cargo'],timely=v['cargo_ontime'])
def main(out):
    import pandas as pd
    cases_out=[];detail=[];paired=[]
    for n,i,key,x,plans in pairs():
        b=read(B/f'{n}_{i:02d}.json');assert key==b['id']
        verify_orig(n,x,b)
        for label,v in plans.items():cases_out.append(compare(n,i,x,b,label,v,detail))
    assert len(cases_out)==256
    table(out/'cases.csv',cases_out);write(out/'matrices.json',detail)
    df=pd.DataFrame(cases_out)
    df.drop(columns='i').groupby(['n','model']).sum().to_csv(out/'totals.csv')
    for n,p,q in [(100,'e10','e9'),(200,'e6','e7')]:
        rng=np.random.default_rng(261222190+n);ix=rng.integers(32,size=(20000,32))
        for f in 'retained max_keep max_people matched0 matched5 ordered cargo timely'.split():
            tab=df[df.n==n].pivot(index='i',columns='model',values=f)
            d=(tab[q]-tab[p]).to_numpy()
            lo,hi=np.quantile(d[ix].mean(axis=1),[.025,.975])
            paired.append(dict(n=n,ref=p,alt=q,field=f,difference=d.mean(),lo=lo,hi=hi,wins=(d>0).sum(),ties=(d==0).sum(),loss=(d<0).sum()))
    table(out/'paired.csv',paired);print(len(cases_out))
if __name__=='__main__':main(new())
