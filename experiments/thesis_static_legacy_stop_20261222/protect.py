"""Post-hoc, no resequencing: identify candidate fourth orders compatible with original stop times."""
from insertions import *
def times(x,q):
    xy=[x['depot']]+x['loc'];w=x['time_windows']
    t=max(10,w[q[0]-1][0]-.4*dist(xy[0],xy[q[0]]));p=0
    z={-1:t}
    for a in q:
        t=max(t+.4*dist(xy[p],xy[a]),w[a-1][0])
        z[a]=t;t+=.05;p=a
    z[0]=t+.4*dist(xy[p],xy[0])
    return z
def main(out):
    folder=D/out;check(folder.parent==D);folder.mkdir()
    cases=[];witnesses=[]
    for n,e in ((100,9),(100,10),(200,6),(200,7)):
        for i,x in enumerate(dataset(n)):
            r=plan(n,e,i)
            m,trips=verify(r,x,n)
            if not trips or len(trips[-1])!=6:continue
            q=trips[-1];t=times(x,q)
            residue=sorted(a['rej'][0]+1 for a in r['hist'] if a['rej'] and a['prev'])
            choices=[]
            for k in residue:
                for j in range(7):
                    a=q[:j]+[k]+q[j:]
                    for l in range(j+1,8):
                        b=a[:l]+[k+n]+a[l:]
                        v=feas(x,n,b)
                        if v is None:continue
                        s=times(x,b)
                        fixed=all(abs(s[u]-t[u])<1.e-10 for u in t)
                        pax=all(abs(s[u]-t[u])<1.e-10 for u in q if x['node_type'][u-1])
                        on=s[k+n]<=x['time_windows'][k+n-1][1]+1e-12
                        goods=x['node_type'][k-1]==0
                        choices.append(dict(k=k,nodes=b,km=v['km'],fixed=fixed,pax=pax,goods=goods,ontime=on))
            valid=[z for z in choices if z['fixed']]
            cargo=[z for z in valid if z['goods']]
            timely=[z for z in cargo if z['ontime']]
            entry=dict(n=n,epoch=e,i=i,forced=len(residue),tested=28*len(residue),choices=len(choices),preserve_pax=sum(z['pax'] for z in choices),fixed=len(valid),
                fixed_goods=len(cargo),fixed_timely=len(timely))
            cases.append(entry)
            if not choices:continue
            z=min(timely or cargo or valid or choices,key=lambda a:a['km'])
            schedule=actions(trips[:-1]+[z['nodes']],n)
            checked=evaluate(x,schedule,Scenario(n,(n+5)//6))
            check(checked['pax']+checked['cargo']==m['done']+1 and checked['trips']==m['trips'],'served')
            witnesses.append(dict(n=n,e=e,i=i,original=q,chosen=z,prev=times(x,q),new=times(x,z['nodes']),total_km=checked['km'],trips=checked['trips'],
                pax=checked['pax'],cargo=checked['cargo'],ontime=checked['cargo_ontime']))
    table(folder/'cases.csv',cases)
    (folder/'witnesses.json').write_text(json.dumps(witnesses,indent=1))
    for label in [(100,9),(100,10),(200,6),(200,7),None]:
        g=[r for r in cases if not label or (r['n'],r['epoch'])==label]
        print(label,len(g),sum(v['tested'] for v in g),*[sum(r[k]>0 for r in g) for k in ('choices','preserve_pax','fixed','fixed_goods','fixed_timely')])
if __name__=='__main__':main(sys.argv[1])
