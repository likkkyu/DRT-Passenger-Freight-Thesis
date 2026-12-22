"""Enumerate every timely fourth freight insertion at fixed departure, return and original station service times."""
from protect import *
def main(out):
    f=D/out;check(f.parent==D);f.mkdir()
    rows=[]
    for n,e in [(100,9),(100,10),(200,6),(200,7)]:
        for i,x in enumerate(dataset(n)):
            r=plan(n,e,i)
            m,ts=verify(r,x,n)
            q=ts[-1]
            if len(q)!=6:continue
            old=times(x,q)
            p=[u for u in q if u<=n and x['node_type'][u-1]]
            xy=[x['depot']]+x['loc']
            base=feas(x,n,q)
            check(base is not None)
            for ev in r['hist']:
                if not ev['prev'] or not ev['rej']:continue
                k=ev['rej'][0]+1
                if x['node_type'][k-1]:continue
                for j in range(7):
                    z=q[:j]+[k]+q[j:]
                    for l in range(j+1,8):
                        a=z[:l]+[n+k]+z[l:]
                        b=feas(x,n,a)
                        if not b:continue
                        u=times(x,a)
                        if u[n+k]>x['time_windows'][n+k-1][1]+1e-12 or any(abs(u[id]-old[id])>=1e-10 for id in old):continue
                        s=sum(10*dist(xy[a[t]],xy[a[t+1]]) for t in range(j,l) if any(a.index(h)<=t<a.index(n+h) for h in p))
                        rows.append(dict(n=n,epoch=e,i=i,sha=x['sha'],pax=len(p),freight=k,position=j,delivery=l,km=b['km']-base['km'],shared_km=s))
    table(f/'timely.csv',rows)
    for g in (rows,[v for v in rows if v['pax']],[v for v in rows if v['shared_km']>0]):
        print(len(g),len({(v['n'],v['epoch'],v['i']) for v in g}),len({v['sha'] for v in g}),sum(v['position']+1==v['delivery'] for v in g))
if __name__=='__main__':main(sys.argv[1])
