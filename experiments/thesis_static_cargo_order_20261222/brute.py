"""Independent check on small complete trips. No C++ branch bounds or shared dominance rules."""
from local import *

def brute(x,n,p):
    xy=[x['depot']]+x['loc'];w=x['time_windows']
    pax={a for a in p if x['node_type'][a-1]}
    dist={(a,b):10*math.dist(xy[a],xy[b]) for a in (0,*p)for b in (0,*p)}
    def run(a):
        dep=max(10.,w[a[0]-1][0]-dist[0,a[0]]/25)
        start={};late={};t=dep;km=kwh=0.;stops=collections.Counter();active=set()
        prev=mass=0
        for u in (*a,0):
            d=dist[prev,u];km+=d;kwh+=.18*d*(1+mass/10000)
            arr=t+d/25
            if not u:return dep,arr,km,kwh,start,late,stops
            lo,hi=w[u-1];t0=max(arr,lo)
            if u<=n and t0>hi+1.e-12:return
            start[u]=t0
            if u in pax:
                mass+=65*round(x['demand_passenger'][u-1]*15)
                if u<=n:active.add(u)
                else:active.remove(u-n)
            else:
                mass+=round(x['demand_cargo'][u-1]*20)
                stops.update(active)
                if u>n:late[u]=max(0.,arr-hi)
            t=t0+.05;prev=u
    dep,ret,km,energy,st,late,stop=run(p)
    bad=sum(d>0 for d in late.values())
    gains=[[0]*3 for _ in range(4)]
    assert len(p)<=10 # at most five active orders; loads fixed by passenger order, max 15 kg
    def orders(pre,left):
        if not left:
            yield pre;return
        seen=False
        for a in left:
            if a in pax:
                if seen:continue
                seen=True
            if a>n and a-n in left:continue
            yield from orders(pre+(a,),tuple(v for v in left if v!=a))
    trials=0
    for route in orders((),p):
        trials+=1
        if route[0]!=p[0] and max(10.,w[route[0]-1][0]-dist[0,route[0]]/25)!=dep:continue
        z=run(route)
        if not z:continue
        d,t,k,e,v,l,s=z
        if t>ret+1e-12 or t>min(16,d+3)+1e-12 or any(st[a]!=v[a]for a in pax):continue
        if any(l[a]>late[a]+1e-12 or (not late[a] and l[a]) for a in l):continue
        gain=bad-sum(a>0 for a in l.values())
        if gain<=0:continue
        for flag in range(4):
            if (flag&1)and any(s[k]>stop[k]for k in s):continue
            if (flag&2)and any(v[k]>st[k]+1e-12 for k in v if k<=n):continue
            for mode in range(3):
                if mode<2 and (k>km+1e-10 or e>energy+1e-10):continue
                if not mode and any(v[k]>st[k]+1e-12 for k in l):continue
                gains[flag][mode]=max(gains[flag][mode],gain)
    return trials,gains

def main(out,lib):
    f=library(lib)
    records=[];found=collections.Counter()
    src=Source()
    # Select with and without gains, 4 and 5 orders, 3 algorithms, pure and mixed routes.
    for tag,n,i,x,plans in src.cases():
        if n!=200:continue
        for (m,j),b in plans.items():
            for ip,p in enumerate(split(b['actions'],n)):
                if not p or len(p) not in (8,10):continue
                orig=trace(x,n,p)
                if not any(orig[-1].values()):continue
                g=examine(f,x,n,p,orig)[1][-1][1]
                k=m,len(p),len(orig[-1])*2==len(p),bool(g)
                if found[k] or (len(p)==10 and k[2] and m!='DRL'):continue
                found[k]+=1
                trials,gains=brute(x,n,p)
                for flag,v in enumerate(gains):
                    nodes,res=examine(f,x,n,p,orig,flags=flag)
                    assert [z[1] for z in res]==v and not any(z[2] for z in res)
                    records.append(dict(i=i,m=m,j=j,slot=ip,orders=len(p)//2,pure=k[2],trials=trials,flag=flag,**dict(zip(modes,v))))
        if i>=40:break
    table(out/'brute.csv',records)
    print(len(found),sum(z['trials'] for z in records if z['flag']==0),len(records))
if __name__=='__main__':main(fresh(),sys.argv[2])
