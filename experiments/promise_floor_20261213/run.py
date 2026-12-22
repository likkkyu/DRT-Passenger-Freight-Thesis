from pathlib import Path
import copy,gzip,json,time,hashlib,sys,os
from multiprocessing import Pool
N=Path(__file__).resolve().parent
E=N.parent/'dynamic_calibrated_20261212'
sys.path.insert(0,str(E))
import simulate as orig
from crosscheck import verify,inputs
# Give simulation, candidate filter and log auditor the same isolated window view.
basecase=orig.case
def isolated(i):
    engine,*rest=basecase(i)
    return (copy.copy(engine),*rest)
orig.case=isolated
OnlineBase=orig.Online
class Floor(OnlineBase):
    def _decision_epoch(self,now):
        if not hasattr(self,'floor_set'):
            assert now==0 and len(self.service_promises)>0
            self.floor_set=True
            if self.lead>=0:
                e=self.engine
                if hasattr(e,'_flat_times'):del e._flat_times
                e.s=self.sample=dict(self.sample)
                tw=self.sample['time_windows']=[list(row) for row in self.sample['time_windows']]
                for v,info in self.service_promises.items():
                    assert info['accept_time']==0 and self.sample['node_type'][v-1]==1
                    tw[v-1][0]=max(tw[v-1][0],10+(info['pickup_start']-self.lead)/60)
        return super()._decision_epoch(now)
orig.Online=Floor
arms=[(a,0) for a in ['A1','A2','A3','B1','B2','B3']]+[(a,r) for a in ['B2','B3'] for r in (10,20)]
def trial(i,j,a,r,lead,fast=True):
    Floor.lead=lead
    x=orig.simulate(i,j,a,reserve=r,fast=fast)
    return json.loads(json.dumps(x))
def record(x,lead):
    digest=hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    x['lead']=lead
    row,rides=verify(x)
    i=x['i'];_,h,_,w,p,_,_,target,dep,ref=inputs(i,x['arm'][0])
    stop={z['node']:z for z in x['log'] if z['event']=='service'}
    times=[];stays=[];extra=[];long=[]
    for v,t in target.items():
        z=stop[v];b=stop[v+50];s=z['start']
        lo=w[v,0] if lead<0 else max(w[v,0],t-lead)
        assert abs(s-max(lo,z['arrival']))<1e-6
        held=max(0,s-max(z['arrival'],w[v,0]))
        dt=b['start']-z['finish'];bad=dt>min(70,h[v,v+50]+30)+.006
        ok=(s<=w[v,1]+.006 and b['arrival']<=w[v+50,1]+.006 and b['finish']<=360.006 and not bad and s<=t+5.006)
        times.append([v,t,s,dt,held,int(ok),int(bad)])
        stays.append(held)
        extra.append(max(0,s-t))
        long.append(s>t+10.006)
    assert sum(t[5] for t in times)==row['paxok']
    row.update(lead=lead,hold=sum(stays),held=sum(t>.006 for t in stays),ride_minutes=sum(rides),late_minutes=sum(extra),above10=sum(long),run_hash=digest)
    return [row,times,x['choices'],x['counts']]
def run(key):
    i,j=key;path=N/'raw'/f'{i:03}_{j:02}.json.gz'
    if path.exists():
        with gzip.open(path) as f:assert len(json.load(f))==30
        return i,j,'cached'
    archive={}
    for r in (0,10):
        with gzip.open(E/'raw'/f'{i:03}_{j:02}_20_{r}.json.gz') as f:
            for x in json.load(f):archive[x['arm'],r]=x
    rows=[]
    for a,r in arms:
        base=None
        for lead in [-1,5,0]:
            x=trial(i,j,a,r,lead)
            if lead<0 and r<20:assert x==archive[a,r],(i,j,a,r)
            pax={k:v for k,v in x['promises'].items() if v['accept_time']==0}
            if base is None:base=pax
            assert base==pax
            rows.append(record(x,lead))
    tmp=path.with_suffix('.tmp')
    with gzip.open(tmp,'wt',compresslevel=3) as f:json.dump(rows,f,separators=(',',':'),allow_nan=False,default=lambda x:x.item())
    tmp.replace(path)
    return i,j,'ok'
if __name__=='__main__':
    jobs=[(s['scene'],j) for s in orig.scenes for j in range(30)]
    assert len(jobs)==len(set(jobs))==960
    t=time.monotonic()
    with Pool(5) as pool:
        for k,ans in enumerate(pool.imap_unordered(run,jobs),1):
            if k==1 or not k%25 or k==960:print(k,ans,round(time.monotonic()-t,2),flush=True)
