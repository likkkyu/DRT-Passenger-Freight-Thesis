"""Enumerate single pair insertions into a three-order closing trip, retain old node ordering, verify a concrete rescue witness."""
from audit import *
from math import dist
def plan(n,e,i,guard=False):
    j=i//3*3
    base=D/('pilot' if (n,e,j)==(200,6,0) else f'n{n}e{e}')
    f=base/f'guard_{j}.json'
    return read(f if guard and f.exists() else base/f'raw_{j}.json')[i-j]
def feas(x,n,q):
    xy=[x['depot']]+x['loc'];tw=x['time_windows']
    start=clock=max(10,tw[q[0]-1][0]-dist(xy[0],xy[q[0]])*.4)
    prev=0;board={};p=g=0;km=late=0.;peak=0.
    for a in q:
        length=dist(xy[prev],xy[a])*10
        km+=length
        t=clock+length/25
        l,r=tw[a-1]
        clock=max(t,l)+.05
        if clock>16+1e-12:return
        p+=round(15*x['demand_passenger'][a-1]);g+=round(20*x['demand_cargo'][a-1])
        if a<=n:
            if t>r+1e-12 or p>15 or g>20:return
            board[a]=clock
        else:
            u=a-n
            ride=clock-.05-board.pop(u)
            if x['node_type'][a-1]:
                if ride>min(70/60,.5+.4*dist(xy[a],xy[u]))+1e-12 or t>r+1e-12:return
            else:late+=max(t-r,0)*60
        prev=a
    back=dist(xy[prev],xy[0])*10
    end=clock+back/25
    if end>16+1e-12 or end>start+3+1e-12:return
    return dict(km=km+back,dep=start,end=end,minutes=(end-start)*60,late=late)
def actions(routes,n):
    return [a for q in routes for a in q+[0]]+[2*n+1]*(n-sum(len(q)//2 for q in routes))
def enumerate_one(n,e,i,x,r):
    m,trips=verify(r,x,n)
    if not m['short']:return
    check(len(trips[-1])<8 and m['short']==1,'short')
    q=trips[-1]
    residue={a['rej'][0]+1 for a in r['hist'] if a['rej'] and a['prev']}
    check(len(residue)==m['inroute'])
    out=dict(n=n,epoch=e,i=i,old=len(q)//2,forced=len(residue),tested=0,distinct=0,choices=0,same_first=0,after_three=0)
    if len(q)!=6:return out,None
    found=[];ids=set()
    for k in sorted(residue):
        for j in range(7):
            a=q[:j]+[k]+q[j:]
            for l in range(j+1,8):
                b=a[:l]+[k+n]+a[l:]
                out['tested']+=1
                v=feas(x,n,b)
                if v is None:continue
                ids.add(k)
                out['choices']+=1;out['same_first']+=int(j>0);out['after_three']+=int(j>=3)
                found.append((j,v['late'],v['km'],k,b,v))
    out['distinct']=len(ids)
    if not found:return out,None
    j,_,_,k,b,v=min(found,key=lambda a:(-a[0],a[1],a[2],a[3]))
    rec=evaluate(x,actions([b],n),Scenario(n,(n+5)//6))
    check(rec['pax']+rec['cargo']==4 and abs(rec['km']-v['km'])<1e-6 and abs(rec['cargo_late_min']-v['late'])<1e-6)
    return out,dict(**out,base=q,chosen=b,new_id=k,kept_prefix=j,metrics=v)
def main(out,first=False):
    folder=D/out;check(folder.parent==D);folder.mkdir()
    vals=[];ext=[];rescued=[]
    for n,e in ([(200,7)] if first else [(200,7),(200,6),(100,9),(100,10)]):
        xs=dataset(n)
        for i in range(1 if first else 18):
            x=xs[i];r=plan(n,e,i)
            result=enumerate_one(n,e,i,x,r)
            if not result:continue
            row,c=result
            vals.append(row)
            if not c:continue
            ext.append(c)
            if n==200 and e==7 and i==0:
                prefix=c['chosen']
                other=plan(n,6,i)
                _,q=verify(other,x,n)
                left=[t for t in q if len(t)>=8 and set(t).isdisjoint(prefix)]
                act=actions([prefix]+left,n)
                audit=evaluate(x,act,Scenario(n,(n+5)//6))
                save=folder/'witness.json'
                save.write_text(json.dumps(dict(insert=c,actions=act,checked=audit),indent=1))
                print(c,'with extra trips',audit['pax'],audit['cargo'],audit['trips'])
    table(folder/'short.csv',vals)
    (folder/'choices.json').write_text(json.dumps(ext,indent=1))
    print('short',len(vals),'size3',sum(v['old']==3 for v in vals),'found',len(ext))
if __name__=='__main__':main(*sys.argv[1:])
