"""Enumerate dropoffs between fixed pickup slots on a single trip. Minutes."""
from people import *
EPS=1e-9
class Limit(Exception):pass
class Tour:
    def __init__(self,s,r):
        n=self.n=len(s['loc'])//2;self.r=r
        self.picks=[j for j in r if j<=n]
        xy=[s['depot']]+s['loc']
        nodes=[0]+r
        d=self.d={u:{v:math.dist(xy[u],xy[v])*10 for v in nodes}for u in nodes}
        self.pax={v:round(s['demand_passenger'][v-1]*15)for v in r}
        self.cargo={v:round(s['demand_cargo'][v-1]*20)for v in r}
        self.low={v:s['time_windows'][v-1][0]*60 for v in r}
        self.pseq=[j for j in r if self.pax[j]]
        self.clock={}
        self.depart=t=max(600,self.low[r[0]]-d[0][r[0]]*2.4)
        u=h=f=0;km=en=cost=0.
        for v in r:
            x=d[u][v];km+=x;en+=x*.18*(1+(65*h+f)/10000)
            begin=max(t+x*2.4,self.low[v]);self.clock[v]=begin
            if v>n:cost-=self.pax[v]*(begin-self.clock[v-n]-3)
            h+=self.pax[v];f+=self.cargo[v]
            t=begin+3;u=v
        self.ret=t+d[u][0]*2.4
        self.base=(cost,km+d[u][0],en+d[u][0]*.18)
    def optimize(self,cap=30000):
        n,d,clock,pax,cargo=self.n,self.d,self.clock,self.pax,self.cargo
        best=[self.base,self.base];chosen=[self.r,self.r]
        picks=self.picks;route=[];self.count=0;cut=False
        def dfs(u,t,h,f,i,active,k,km,en,cost):
            if self.count>=cap:raise Limit
            self.count+=1
            if km+d[u][0]>self.base[1]+EPS or en+.18*d[u][0]>self.base[2]+EPS or t+d[u][0]*2.4>self.ret+EPS:return
            if i<len(picks) and t+d[u][picks[i]]*2.4>clock[picks[i]]+EPS:return
            for v in active:
                if t+d[u][v]*2.4>clock[v]+EPS:return
            if not active and i==len(picks):
                assert not h and not f
                score=cost,km+d[u][0],en+.18*d[u][0]
                for m in (0,1) if k>=0 else (1,):
                    if cost<self.base[0]-1e-7 and score<best[m]:
                        best[m]=score;chosen[m]=route.copy()
                return
            opts=list(active)
            if i<len(picks):opts.append(picks[i])
            for v in opts:
                seg=d[u][v];st=t+2.4*seg
                if st>clock[v]+EPS:continue
                a,b=h+pax[v],f+cargo[v]
                if a>15 or b>20:continue
                nxt=k
                if k>=0 and pax[v]:nxt=k+1 if self.pseq[k]==v else -1
                if v<=n:
                    if len(active)>=6:continue
                    q=active+(v+n,);j=i+1;st=clock[v];y=cost
                else:
                    q=tuple(z for z in active if z!=v);j=i
                    st=max(self.low[v],st)
                    y=cost-pax[v]*(st-clock[v-n]-3)
                route.append(v)
                dfs(v,st+3,a,b,j,q,nxt,km+seg,en+seg*.18*(1+(65*h+f)/10000),y)
                route.pop()
        if self.pseq:
            try:dfs(0,self.depart,0,0,0,(),0,0.,0.,0.)
            except Limit:cut=True
        assert best[0][0]+EPS>=best[1][0]
        return dict(states=self.count,cut=cut,base=self.base,best=best,chosen=[r if r!=self.r else None for r in chosen])
def source():
    raw=read(checked(F,'full_a/inputs.json'));files={}
    for name,h in raw.items():
        p=ROOT/name
        if p.parent.parent.name!='raw' or not p.parent.name.isdigit()or len(p.stem.split('_'))!=3:continue
        i,m,j=p.stem.split('_')
        if m in ('DRL','GA','SA'):files[int(p.parent.name),int(i),m,int(j)]=(p,h)
    assert len(files)==8800
    for n in (25,50,100,200):
        file=E/f'wtc_four_20261221/frozen/n{n}.jsonl.gz'
        assert sha(file)==raw[str(file.relative_to(ROOT))]
        with gzip.open(file)as stream:
            for obj in map(json.loads,stream):
                if obj['i']<0:continue
                runs={}
                for m in ('DRL','GA','SA'):
                    for j in range(1 if m=='DRL' else 5):
                        key=(n,obj['i'],m,j)
                        p,h=files.pop(key);buf=p.read_bytes()
                        assert hashlib.sha256(buf).hexdigest()==h
                        runs[key]=split(json.loads(buf)['best']['actions'],n)
                yield obj['sample'],runs
    assert not files
def main(out):
    import time
    out.mkdir();report=[];start=time.process_time()
    with gzip.open(out/'changes.jsonl.gz','xt',compresslevel=2)as dest:
        for s,runs in source():
            cache={}
            for key,trips in runs.items():
                n,i,m,j=key;res=Counter();changes={}
                for it,r in enumerate(trips):
                    k=tuple(r)
                    if k not in cache:
                        cache[k]=Tour(s,r).optimize()
                        res['fresh']+=1
                    z=cache[k];res['states']+=z['states'];res['cut']+=int(z['cut']);res['trips']+=1
                    res['ride']+=z['base'][0]
                    if any(z['chosen']):changes[it]=z['chosen']
                    for mode,u in enumerate(z['chosen']):
                        res['changed'+str(mode)]+=int(u is not None)
                        for fld,a,b in zip(('save','km','energy'),z['base'],z['best'][mode]):res[fld+str(mode)]+=a-b
                report.append(dict(n=n,i=i,m=m,j=j,fresh=res.pop('fresh',0),**res))
                dest.write(json.dumps([key,changes],separators=(',',':'))+'\n')
            if i%50==49:print(n,i,len(report),round(time.process_time()-start,1),flush=True)
    table(out/'gains.csv',report)
if __name__=='__main__':main(P/sys.argv[1])
