"""Necessary condition for punctual delivery with fixed passenger appointments:
keep all passengers and just the parcel in question. Minimum orders/trip relaxed.
The full original trip might still be unable to serve all individually feasible parcels."""
from core import *
from statistics import fmean
from collections import defaultdict

def can_serve(s,b,pax,k,orig=False):
    # Place pickup and delivery in gaps of fixed passenger service. Time in hours.
    dep=b['depart']
    top=min(16.,dep+3.)
    hh=0
    anchors=[(0,dep,0)]
    for a in pax:
        hh+=1 if a<=s.n else -1
        anchors.append((a,b['times'][a]+.05,hh))
    anchors.append((0,top+.05,0))
    def gap(j,a,early):
        u,t,count=anchors[j]
        v,next_end,_=anchors[j+1]
        lo,hi=s.tw[a]
        time=max(t+s.d(u,a)/25,lo,early)
        if time>hi+1.e-12:return False
        return time+.05+s.d(a,v)/25<=next_end-.05+1.e-12
    for j,(a,ready,cnt) in enumerate(anchors[:-1]):
        if cnt>=6:continue
        pk=max(s.tw[k][0],ready+s.d(a,k)/25)
        if pk>s.tw[k][1]+1.e-12:continue
        dest=k+s.n
        # Triangle inequality: direct arrival from a is a redundant lower bound in this gap.
        if gap(j,dest,pk+.05+s.d(k,dest)/25):return True
        if not gap(j,k,pk):continue
        for l in range(j+1,len(anchors)-1):
            if anchors[l][2]>=6:break
            if gap(l,dest,0):return True
    return False

def independent(s,b,anchors,k):
    # Enumerate insertions and replay a complete restricted sequence in minutes.
    for i in range(len(anchors)+1):
        for j in range(i,len(anchors)+1):
            order=anchors[:i]+[k]+anchors[i:j]+[k+s.n]+anchors[j:]
            t=b['depart']*60
            at=load=0
            for a in order:
                arrive=t+2.4*s.d(at,a)
                t=max(arrive,s.tw[a][0]*60)
                if s.pax[a]:
                    if t>b['times'][a]*60+1.e-8:break
                    t=b['times'][a]*60
                elif t>s.tw[a][1]*60+1.e-8:break
                load+=1 if a<=s.n else -1
                if load>6:break
                t+=3
                at=a
            else:
                if t+2.4*s.d(at,0)<=min(960,b['depart']*60+180)+1.e-8:return True
    return False

def main(d,out):
    freeze()
    src=json.loads((d/'meta.json').read_text())['source']
    latest={(int(r['n']),int(r['i']),r['method'],int(r['rep'])):r for r in rows(d/'runs.csv') if r['phase']=='C'}
    listing=[]
    totals=[]
    groups=defaultdict(list)
    for index,(n,i,x,arms) in enumerate(cases(src)):
        s=Instance(x,n)
        for (m,j),a in arms.items():
            r=latest.pop((n,i,m,j))
            tags=dict(n=n,i=i,method=m,rep=j)
            fixed=isolated=late=0
            for h,p in enumerate(trips(n,a['actions'])):
                b=s.replay(p)
                pax=[z for z in p if s.pax[z]]
                for z,val in b['delays'].items():
                    if not val: continue
                    k=z-n
                    late+=1
                    free=can_serve(s,b,[],k)
                    ok=can_serve(s,b,pax,k)
                    check(not ok or free,'subset')
                    if not ok or index%10==0:
                        check(independent(s,b,pax,k)==ok,'independent',n,i,m,j,h,k)
                    if not ok:
                        listing.append(dict(**tags,trip=h,order=k,without_pax=int(free),late_min=val))
                        if free:fixed+=1
                        else:isolated+=1
            check(late==int(r['late']),'input')
            remaining=late-int(r['gain'])
            check(remaining>=fixed+isolated,'bound')
            row=dict(late=late,recovered_net=int(r['gain']),remaining=remaining,
                impossible_alone=isolated,incompatible_with_passengers=fixed,joint_minimum=remaining-isolated-fixed)
            totals.append(dict(**tags,**row))
            groups[n,m].append(row)
        if index%100==0:print(index,n,i,flush=True)
    check(not latest,'incomplete')
    table(out/'incompatible.csv',listing)
    table(out/'cases.csv',totals)
    table(out/'summary.csv',[dict(n=n,method=m,runs=len(v),**{k:fmean(r[k] for r in v) for k in v[0]}) for (n,m),v in sorted(groups.items())])

if __name__=='__main__':main(P/sys.argv[1],output(sys.argv[2]))
