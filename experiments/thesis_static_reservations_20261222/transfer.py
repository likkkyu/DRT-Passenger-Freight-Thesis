"""Tests of removing one extra trip. No repeated insertion into the same recipient in this test."""
from access import *
class Network:
    def __init__(self,n,i,x,b):
        self.n=n;self.x=x;self.b=b;self.i=i
        self.xy=[x['depot']]+x['loc']
        self.w=x['time_windows'];self.mass=[0]+[round(v*20)for v in x['demand_cargo']]
        self.dist=[[math.dist(a,d)*10 for d in self.xy] for a in self.xy]
        self.g=b['extra']
        self.cap={};self.orig={}
        for j,r in enumerate(self.g):
            dep,ret,s=schedule(x,n,r)
            for k in r:
                if k>n:self.cap[k]=max(s[k],self.w[k-1][1])
            self.orig[j]=(self.length(r),dep,ret,r)
        self.baseline=fleet(self.orig.values())
        self.before=sum(z[0]for z in self.orig.values())
        self.limit,self.chains=blocks(b)
    def length(self,r):
        return sum(self.dist[u][v]for u,v in zip([0]+r,r+[0]))
    def cargo(self,r):
        u=on=kg=0;t=10.
        for v in r:
            lo,hi=self.w[v-1]
            t=max(lo,t+self.dist[u][v]/25)
            if v<=self.n:
                if t>hi+TOL:return
                on+=1
            else:
                if t>self.cap[v]+TOL:return
                on-=1
            kg+=self.mass[v]
            if kg>20 or on>6:return
            u=v;t+=.05
        end=t+self.dist[u][0]/25
        if end>16+TOL:return
        # The original first-window convention, delayed just enough to fit 3 hours.
        d=max(10.,self.w[r[0]-1][0]-self.dist[0][r[0]]/25,end-3)
        if d>10.+TOL:
            u=0;t=d
            for v in r:
                lo,hi=self.w[v-1];t=max(lo,t+self.dist[u][v]/25)
                if t>(hi if v<=self.n else self.cap[v])+TOL:return
                u=v;t+=.05
            end=t+self.dist[u][0]/25
        if end>min(d+3,16.)+TOL:return
        return d,end
    def freight(self,j,k):
        km,_,_,r=self.orig[j];best=None;value=math.inf
        # Enumerate all pair placements, pruning only by mileage of a feasible incumbent.
        for p in range(len(r)+1):
            for q in range(p,len(r)+1):
                z=r[:p]+[k]+r[p:q]+[k+self.n]+r[q:]
                dist=self.length(z)-km
                if dist>=value:continue
                ans=self.cargo(z)
                if ans is None:continue
                d,t=ans;value=dist
                best=dict(j=j,k=k,delta=dist,dep=d,ret=t,path=z,bus=False)
        return best
    def solve(self):
        h=len(self.g);z=h+len(self.b['original'])
        host={}
        for u in edges(self.x,self.n,self.b,self.limit):
            if u['handle'] or u['order']+self.n not in self.cap:continue
            j=u['trip'];k=u['order']
            km=self.length(u['path'])-self.length(self.b['original'][j])
            ret=audit(self.n,self.x,self.b,u,self.limit)[3]
            for a in [1,2]:
                if a==1 and u['tail']:continue
                if (a,k,h+j)in host and host[a,k,h+j]['delta']<=km:continue
                host[a,k,h+j]=dict(j=j,k=k,delta=km,dep=self.b['pax']['departures'][j],ret=ret,path=u['path'],bus=True)
        for gone,r in enumerate(self.g):
            ks=[x for x in r if x<=self.n]
            choices={};bound=collections.Counter()
            for k in ks:
                for j in range(h):
                    if j==gone:continue
                    u=self.freight(j,k)
                    if u:
                        for a in range(3):choices[a,k,j]=u
            for a in range(3):
                bank=choices|host
                M=np.array([[bank[a,k,j]['delta']if(a,k,j)in bank else 1e8 for j in range(z)]for k in ks])
                left,right=linear_sum_assignment(M)
                ok=len(left)==len(ks) and M[left,right].max()<1e7
                rec=dict(n=self.n,i=self.i,gone=gone,arm=['freight','fixed','turn'][a],size=len(ks),ok=int(ok),buses=self.baseline,
                    after='',move_bus='',delta='',extra=h)
                change=[]
                if ok:
                    ans={k:v for k,v in self.orig.items()if k!=gone}
                    for p,j in zip(left,right):
                        w=bank[a,ks[p],j];change.append(w)
                        if not w['bus']:ans[w['j']]=(self.length(w['path']),w['dep'],w['ret'],w['path'])
                    rec.update(after=fleet(ans.values()),move_bus=sum(w['bus']for w in change),delta=sum(w['delta']for w in change)-self.orig[gone][0])
                yield rec,change
def fleet(vals):
    intervals=[(a,b+5/60)for _,a,b,_ in vals]
    return max((sum(l<=a and r>a+TOL for l,r in intervals)for a,_ in intervals),default=0)
def main(out):
    log=[];detail=[];t=time.monotonic()
    for n,i,key,x,_ in pairs():
        b=read(B/f'{n}_{i:02d}.json');assert key==b['id']
        for rec,z in Network(n,i,x,b).solve():
            log.append(rec)
            if z:detail.append(dict(**rec,change=z))
        if i%8==0 or i==31:print(n,i,len(log),len(detail),round(time.monotonic()-t,1),flush=True)
    assert len(log)==495*3
    table(out/'removal.csv',log);write(out/'plans.json',detail)
if __name__=='__main__':main(new())
