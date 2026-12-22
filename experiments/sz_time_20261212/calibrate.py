"""OD duration proxies, time/vehicle splits; never export identifiers or GPS fixes."""
from pathlib import Path
import sys,hashlib,json,math
import numpy as np,pandas as pd
from scipy.sparse.csgraph import dijkstra
from scipy.sparse import csr_matrix
import networkx as nx
out=Path(__file__).resolve().parent
net=out.parent/'shenzhen_real_road_20261112'
raw=Path.home()/'个人/深度强化学习/深圳市数据'
src=out.parent/'real_demand_calibration_20261126'
sys.path[:0]=[str(src),str(net)]
import extract_shenzhen_od_aggregates as od
import road_network as rn
gpath=net/'data/futian_luohu_current.json'
g=rn.load_overpass(gpath)
nodes=list(g);ix={k:i for i,k in enumerate(nodes)}
mat=csr_matrix(nx.to_scipy_sparse_array(g,nodelist=nodes,weight='length_km',format='csr'))
mat.indices=mat.indices.astype('int32');mat.indptr=mat.indptr.astype('int32')
meta={'road_nodes':len(g),'road_edges':len(g.edges),'sha256':{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in [gpath,od.SOURCE,raw/'guang.csv']}}
def measure(trips):
    u,du=rn.snap_points(g,[a[1:3] for _,a,b,_,_ in trips])
    v,dv=rn.snap_points(g,[b[1:3] for _,a,b,_,_ in trips])
    a=np.asarray([ix[j] for j in u]);b=np.asarray([ix[j] for j in v])
    z=np.empty(len(a))
    for j in range(0,len(a),64):
        cut=slice(j,j+64)
        z[cut]=dijkstra(mat,directed=True,indices=a[cut])[np.arange(len(a[cut])),b[cut]]
    frame=pd.DataFrame([[i,a[0],b[0],t,d] for i,a,b,t,d in trips],columns=['car','start','end','time','line'])
    frame['offset']=np.maximum(du,dv);frame['km']=z
    frame['base']=z*60/25
    return frame
def clean(x,cap=.1):
    return x[(x.offset<=cap)&(x.km>=.5)&(x.km<=x.line*2.5)&(x.km*60/x.time<=100)].copy()
def tracks(x,shift):
    # guang's latitude field contains east longitudes. Use the explicit UTC suffix.
    x=x.copy();x['sec']=x.sec+shift*3600
    x=x[x.sec.between(36000,57600)].drop_duplicates().sort_values(['id','sec'])
    dup=x.duplicated(['id','sec'],keep=False)
    x.loc[dup,'lat']=np.nan
    results=[]
    for car,rows in x.groupby('id'):
        a=prev=None
        for t,lon,lat in rows[['sec','lat','lon']].itertuples(index=False,name=None):
            b=(t,lon,lat)
            if not od.inside(b,0):
                prev=a=None;continue
            if prev is None or not 0<t-prev[0]<=60 or od.km(prev,b)*3600>120*(t-prev[0]):
                a=b
            prev=b
            if t-a[0]>600:a=b
            d=od.km(a,b)
            if d>=1:
                results.append((car,a,b,(t-a[0])/60,d));a=b
    return results
def pars(x):
    fac=x.time.sum()/x.base.sum()
    ratios=x.time/x.base
    return fac,ratios.std(ddof=1)/ratios.mean()
def metrics(x,pred,label):
    err=pred-x.time
    return [label,len(x),x.car.nunique(),x.time.mean(),err.mean(),abs(err).mean(),np.sqrt((err**2).mean()),np.quantile(abs(err),.9),abs(err).sum()/x.time.sum()]
def fold(x):
    ids=np.random.default_rng(261212).permutation(sorted(x.car.unique()))
    pred=x.base.copy()
    ag=[]
    for test in np.array_split(ids,5):
        mask=x.car.isin(test)
        fac,cv=pars(x[~mask]);pred.loc[mask]*=fac
        ag.append([int((~mask).sum()),int(mask.sum()),fac,cv])
    return pred,ag
a=od.describe(od.extract(od.read()[0],120)[0],0)[0]
assert len(a)==344
if __name__=='__main__':
    b=pd.read_csv(raw/'guang.csv')
    b['sec']=pd.to_timedelta(b.time.str[11:19]).dt.total_seconds().astype(int)
    assert b.time.str.startswith('2014-10-22T').all() and b.time.str.endswith('Z').all()
    meta['guang']=[len(b),b.id.nunique(),int(b.sec.between(7200,28800).sum())]
    checks=[];measures=[];sets={};diag={}
    for label,trips in [('OD',a),('UTC8',tracks(b,8)),('clock',tracks(b,0))]:
        z=measure(trips)
        print(label,len(z),flush=True)
        for threshold in [.05,.1,.15]:
            x=clean(z,threshold);fac,cv=pars(x)
            checks.append([label,threshold,len(z),int((z.offset<=threshold).sum()),len(x),x.car.nunique(),fac,cv,25/fac,x.time.median(),x.km.median()])
        x=sets[label]=clean(z)
        pred,ag=fold(x);meta[label+'_folds']=ag
        measures.extend([metrics(x,x.base,label+'_25'),metrics(x,pred,label+'_cv5')])
        left=x[x.end<=46800];right=x[x.start>=46800]
        assert len(set(left.index)&set(right.index))==0
        meta[label+'_before13']=[len(left),left.car.nunique(),*pars(left)]
        measures.extend([metrics(right,right.base,label+'_pm25'),metrics(right,right.base*pars(left)[0],label+'_pmfit')])
        diag[label]=[np.quantile(x.km,[.05,.5,.95]).tolist(),np.quantile(x.time/x.base,[.05,.5,.95]).tolist()]
    for l in ['UTC8','clock']:
        measures.append(metrics(sets[l],sets[l].base*pars(sets['OD'])[0],l+'_fromOD'))
        measures.append(metrics(sets['OD'],sets['OD'].base*pars(sets[l])[0],'OD_from'+l))
    meta['quantiles']=diag
    for name,data,cols in [('sample',checks,'source offset raw near retained cars multiplier cv speed median_minutes median_km'),('validation',measures,'sample n cars observed bias mae rmse p90ae wape')]:
        s=pd.DataFrame(data,columns=cols.split());s.to_csv(out/(name+'.csv'),index=False);print(s.round(4).to_string(index=False))
    (out/'audit.json').write_text(json.dumps(meta,indent=2,default=float))
