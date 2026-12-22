from expanded import *
from cold import solve as cold
def main(out):
    rows0=[]
    prior={(v['n'],v['i']):v for v in read(A/'efficient_a/choices.json')}
    with compiler(out)as exe:
        for n,i,x,b in locked():
            filename=f'{n}_{i:02d}.json';g=read(D/'expanded_a'/filename)['groups']
            v=g['pure'];q=g['original'];k=v['trips']-1
            if q['trips']>k:continue
            f=D/'expanded_a/routes'/filename
            a=read(f if f.exists()else D/f'route{n}'/filename)
            pure=[a['pool'][j]['path']for j in v['idx']]
            alt=[a['pool'][j]['path']for j in q['idx'] if a['pool'][j]['host']<0]
            seq=inp(n,x,b);logs=[]
            if n==200 and i==7:
                for j,init in enumerate([b['extra'],pure]):
                    logs.append(dict(arm='counter',j=j,**solve(exe,n,261222300+1000*n+10*i+j,k,450,seq,init)))
            for order,t in v['late'].items():
                node=n+int(order);seq[3*node+1]=x['time_windows'][node-1][1]*60+t
            assert k>=2
            for j,init in enumerate([prior[n,i]['left'],alt]):
                for tag,rr in [('pure',pure),('share',init)]:
                    # One carrier vector conveys IDs only. C++ uses no seeded route unless nr>=k.
                    ids=[u for r in rr for u in r]
                    z=cold(exe,n,261222700+1000*n+10*i+j,k,450,seq,[ids])
                    logs.append(dict(arm=tag,j=j,**z))
            write(out/filename,logs)
            for z in logs:rows0.append(dict(n=n,i=i,**{a:t for a,t in z.items()if a not in ('paths','found')}))
            print(n,i,[z['when']for z in logs],flush=True)
    table(out/'jobs.csv',rows0)
if __name__=='__main__':main(fresh())
