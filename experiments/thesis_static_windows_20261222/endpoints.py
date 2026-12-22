"""Independent reconstruction in minutes, grouping paired order outcomes."""
from score import *
def tier(z):
    return max(.06*z,.18*z-3.6,.36*z-14.4)
def reconstruct(s,n,actions):
    xy=[s['depot']]+s['loc']
    p=0
    pickups={}
    values={}
    times=s['time_windows']
    for a in actions:
        if a==0 or a==2*n+1:
            p=0
            continue
        lo,hi=times[a-1]
        dt=24*math.hypot(xy[a][0]-xy[p][0],xy[a][1]-xy[p][1])
        if not p:t=max(600.,60*lo-dt)
        t+=dt
        start=max(t,lo*60)
        if a<=n:
            check(start<=hi*60+1.e-7,'pickup')
            pickups[a]=start
        else:
            k=a-n
            actual=pickups.pop(k)
            direct=24*math.hypot(xy[a][0]-xy[k][0],xy[a][1]-xy[k][1])
            if s['node_type'][k-1]:
                check(t<=hi*60+1e-7 and start-actual-3<=min(direct+30,70)+1e-7,'passenger')
            else:
                last=times[k-1][1]*60
                values[k]=(max(0.,t-60*hi),t-3-direct-last,t-3-direct-actual,start+3-60*hi,
                           hi*60-actual-3-direct,hi*60-t)
        t=start+3
        p=a
    check(not pickups,'open')
    return values

def validate(v,ref):
    delays=[r[0] for r in v.values()]
    check(len(v)==int(ref['served']),'coverage')
    for k,expected in [('legacy',tier(sum(delays))),('per',sum(map(tier,delays))),('linear',sum(delays)*.06),
               ('total_late',sum(delays)),('max_late',max(delays,default=0))]:
        check(abs(float(ref[k])-expected)<1e-6,'fee',k)
    for key,z in [('hit60',sum(d==0 for d in delays)),('within_60_pick',sum(r[2]<=60 for r in v.values())),
         ('done_by',sum(r[3]<=0 for r in v.values())),('over60',sum(d>60 for d in delays))]:
        check(int(ref[key])==z,'event',key)
    for b in (0,30,90,360):
        check(int(ref['hit'+str(b)])==sum(r[1]<=b for r in v.values()),'deadline',b)
    check(all((r[1]<=60)==(r[0]==0) for r in v.values()),'rounding')

def detail(a,b):
    s=a.keys()&b.keys()
    vals={'shared':len(s)}
    for label,test in [('original',lambda x:x[0]==0),('actual',lambda x:x[2]<=60),
                       ('end',lambda x:x[3]<=0),('after_hour',lambda x:x[0]>60)]:
        left={k for k,t in a.items() if test(t)}
        right={k for k,t in b.items() if test(t)}
        vals[label+'_only_first']=len((left-right)&s)
        vals[label+'_only_second']=len((right-left)&s)
        vals[label+'_common_net']=len(left&s)-len(right&s)
        vals[label+'_distinct_net']=len(left-s)-len(right-s)
    vals['pick_slack_net']=sum(a[k][4]-b[k][4] for k in s)
    vals['transit_net']=sum(a[k][2]-b[k][2] for k in s)
    return vals

def audit(folder,out,src):
    freeze()
    refs={(int(r['n']),int(r['i']),r['model'],int(r['rep'])):r for r in rows(folder/'runs.csv')}
    hist=defaultdict(Counter)
    by=defaultdict(list)
    stats=[]
    raw=[]
    for pos,(n,i,x,arms) in enumerate(cases(src)):
        a={}
        for (m,j),r in arms.items():
            ref=refs.pop((n,i,m,j))
            v=reconstruct(x,n,r['actions'])
            validate(v,ref)
            a[m,j]=v
            for ev,ind in [('window',1),('transit',2)]:
                z=hist[n,m,ev]
                z['runs']+=1
                for w in v.values():
                    z[min(181,max(0,math.ceil(w[ind])))]+=1
            for k,w in v.items():
                z=by[n,m]
                z.append(w)
            raw.append(dict(n=n,i=i,method=m,j=j,count=len(v),sum_slack=sum(w[4] for w in v.values()),
               original_only=sum(w[0]==0 and w[2]>60 for w in v.values()),actual_only=sum(w[0]>0 and w[2]<=60 for w in v.values()),
               negative_slack=sum(w[4]< -1.e-6 for w in v.values())))
        model='DRL' if src=='formal' else 'e10' if n==100 else 'e7'
        for m in sorted({k[0] for k in a}-{model}):
            v=[detail(a[model,0],d) for (b,j),d in a.items() if b==m]
            stats.append(dict(n=n,i=i,first=model,other=m,**{k:fmean(u[k] for u in v) for k in v[0]}))
        if pos%200==0:print(pos,n,i,flush=True)
    check(not refs,'missing')
    table(out/'events.csv',raw)
    table(out/'paired.csv',stats)
    summaries=[]
    curves=[]
    for n,model,m in sorted({(r['n'],r['first'],r['other']) for r in stats}):
        group=[r for r in stats if (r['n'],r['other'])==(n,m)]
        summaries.append(dict(n=n,first=model,other=m,**{k:fmean(u[k] for u in group) for k in group[0] if k not in ('n','i','first','other')}))
        for meaning in ('window','transit'):
            one=hist[n,model,meaning]
            two=hist[n,m,meaning]
            x=y=0
            for b in range(181):
                x+=one[b]
                y+=two[b]
                curves.append(dict(n=n,first=model,other=m,measure=meaning,extra=b,
                    a=x/one['runs'],b=y/two['runs'],diff=x/one['runs']-y/two['runs']))
    table(out/'means.csv',summaries)
    table(out/'curves.csv',curves)
    slack=[]
    for (n,m),v in sorted(by.items()):
        slack.append(dict(n=n,method=m,served=len(v),mean_slack=fmean(t[4] for t in v),
            minimum_slack=min(t[4] for t in v),max_slack=max(t[4] for t in v),
            before60=sum(t[4]<60 for t in v),at_least90=sum(t[4]>=90 for t in v),
            actual_only=sum(t[0]>0 and t[2]<=60 for t in v),original_only=sum(t[0]==0 and t[2]>60 for t in v)))
    table(out/'slack.csv',slack)
    print(len(raw),sum(len(v) for v in by.values()))
if __name__=='__main__':audit(D/sys.argv[1],output(sys.argv[2]),sys.argv[3])
