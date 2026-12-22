"""Verify bipartite upper bounds by an independent matching algorithm, and compare the separate-service rule."""
from access import *
import pandas as pd,networkx as nx
def validate():
    tot={(int(r['n']),int(r['i']),r['model']):r for r in rows(D/'keep_a/cases.csv')}
    for z in read(D/'keep_a/matrices.json'):
        r=tot.pop((z['n'],z['i'],z['model']))
        for name,field in [('intersections','max_keep'),('people','max_people')]:
            graph=nx.Graph()
            for i,row in enumerate(z[name]):
                for j,w in enumerate(row):
                    if w:graph.add_edge(i,1000+j,weight=w)
            assert sum(graph[u][v]['weight']for u,v in nx.max_weight_matching(graph))==int(r[field])
    assert not tot
def stats(n,i,x,key,name,rr):
    starts=[];ends=[];times={};people=set();pax=km=eng=0.
    for r in rr:
        dep,ret,s=schedule(x,n,r);starts.append(dep);ends.append(ret)
        xy=[x['depot']]+x['loc'];prev=h=f=0
        for z in list(r)+[0]:
            d=math.dist(xy[prev],xy[z])*10
            km+=d;eng+=.18*d*(1+(h*65+f)/10000)
            if not z:break
            h+=round(x['demand_passenger'][z-1]*15);f+=round(x['demand_cargo'][z-1]*20)
            if z>n:
                if x['node_type'][z-1]:people.add(z-n)
                else:times[z-n]=max(0,(s[z]-x['time_windows'][z-1][1])*60)
            prev=z
    peak=max(sum(a<=t and b+5/60>t+TOL for a,b in zip(starts,ends))for t in starts)
    return dict(n=n,i=i,id=key,method=name,pax=len(people),cargo=len(times),total=len(people)+len(times),timely=sum(v==0 for v in times.values()),
        late=sum(times.values()),trips=len(rr),km=km,energy=eng,peak=peak),times,people
def main(out):
    validate()
    log=[];contr=[];cs=[]
    for n,i,key,x,plans in pairs():
        b=read(B/f'{n}_{i:02d}.json')
        assert b['id']==key
        ref,fr,pp=stats(n,i,x,key,'separate',b['original']+b['extra'])
        log.append(ref)
        for m,v in [('separate',b['full']),*plans.items()]:
            row,tt,people=stats(n,i,x,key,m,split_actions(v['actions'],n))if m!='separate'else (ref,fr,pp)
            for field,k in [('pax','pax'),('cargo','cargo'),('timely','cargo_ontime'),('trips','trips'),('km','km'),('energy','energy_kwh'),('late','cargo_late_min')]:
                assert math.isclose(row[field],v[k],abs_tol=1.e-6),(n,i,m,field,row[field],v[k])
            if m=='separate':continue
            log.append(row);common=tt.keys()&fr.keys()
            cs.append(dict(n=n,i=i,method=m,common=len(common),common_timely=sum(int(tt[k]==0)-int(fr[k]==0)for k in common),
                extra_timely=sum(tt[k]==0 for k in tt.keys()-fr.keys())-sum(fr[k]==0 for k in fr.keys()-tt.keys()),
                pax_only_orig=len(pp-people),pax_only_alt=len(people-pp)))
            assert cs[-1]['common_timely']+cs[-1]['extra_timely']==row['timely']-ref['timely']
    df=pd.DataFrame(log);table(out/'runs.csv',log);table(out/'orders.csv',cs)
    df.drop(columns=['i','id']).groupby(['n','method']).mean().to_csv(out/'means.csv')
    tt=pd.DataFrame(cs)
    for n,g in df.groupby('n'):
        rng=np.random.default_rng(261222191+int(n));ix=rng.integers(32,size=(20000,32))
        for m in sorted(set(g.method)-{'separate'}):
            a=g[g.method==m].sort_values('i');b=g[g.method=='separate'].sort_values('i')
            assert list(a.i)==list(b.i)==list(range(32))
            for k in 'pax cargo total timely trips km energy late peak common_timely extra_timely'.split():
                d=(a[k].to_numpy()-b[k].to_numpy())if k in g else tt[(tt.n==n)&(tt.method==m)].sort_values('i')[k].to_numpy()
                lo,hi=np.quantile(d[ix].mean(1),[.025,.975])
                contr.append(dict(n=n,m=m,k=k,d=d.mean(),lo=lo,hi=hi,pos=(d>1.e-8).sum(),neg=(d< -1.e-8).sum()))
    table(out/'difference.csv',contr)
    print(len(log),len(cs),'matched')
if __name__=='__main__':main(new())
