"""Extra vehicles only, independent of the precommitted passenger bus pool."""
from matched import *
from itertools import permutations
def schedule(s,w,turn=5):
    # Earliest allowed departures under each plan's realized lateness ceiling.
    x=s.e.s
    loc=[x['depot']]+x['loc']
    def drive(a,k):return 24*math.dist(loc[a],loc[k])
    windows=[]
    for u in w['cargo']:
        last=0
        upper=960.
        for k in u['orders'][::-1]:
            lo,hi=x['time_windows'][k-1]
            upper=min(upper-3-drive(k,last),hi*60+w['late'].get(str(k-50),0))
            check(upper>=lo*60-1e-7,'window')
            last=k
        upper-=drive(0,last)
        check(upper>=u['depart']-1e-7,'range')
        windows.append([u['depart'],upper])
    def end(j,t):
        a=0
        for k in w['cargo'][j]['orders']:
            t=max(t+drive(a,k),60*x['time_windows'][k-1][0])+3
            a=k
        return t+drive(a,0)
    n=len(windows)
    chains={0:[]}
    for count in range(1,n+1):
        for perm in permutations(range(n),count):
            ready=600.
            run=[]
            for j in perm:
                low,hi=windows[j]
                dep=max(ready,low)
                if dep>hi+1e-7:break
                back=end(j,dep)
                check(back<=min(960,dep+180)+1.e-7,'return')
                ready=back+turn
                run.append((j,dep,back))
            else:chains[sum(1<<j for j in perm)]=run
    dp=[[]]
    for m in range(1,1<<n):
        dp.append(min(([r]+dp[m^a] for a,r in chains.items() if a and (m&a)==a),key=len))
    check(len(dp[-1])<=w['peak'],'cannot increase')
    return dict(num=len(dp[-1]),windows=windows,buses=dp[-1])
def main(out):
    src=HERE/'frozen'
    z=read(src/'options.json')
    items=defaultdict(list)
    for ix,q in z.items():
        if not (q['plan']['source'].startswith(('12_','26_'))):items[q['i']].append(ix)
    with (src/'pure.csv').open(encoding='utf-8-sig') as f:ref={int(r['i']):r['base_id'] for r in csv.DictReader(f) if r['flex']=='1' and r['trial']=='0'}
    buses={};groups=defaultdict(list)
    for s,*_ in dataset():
        def w(ix):return z[ix]['plan']
        i=s.i
        p=ref[i]
        for ix in items[i]:buses[ix]=schedule(s,w(ix))
        base=buses[p]['num']
        for fixed in (1,0):
            for tol in (0,3,5,10):
                for constraint in ('any','cap','min'):
                    valid=[a for a in items[i] if (not fixed or w(a)['locked']) and w(a)['delay']<=tol+1.e-8 and
                        compliant(w(a),w(p)) and (constraint=='any' or buses[a]['num']<=base)]
                    for pref in 'AC':
                        def rank(ix):
                            a=w(ix)
                            extra=(a['extra'],buses[ix]['num'] if constraint=='min' else 0)
                            if pref=='A':return (*extra,key(a))
                            return (*extra,-a['ontime'],round(a['delay'],7),a['shifted'],round(a['advance'],7),key(a))
                        ix=min(valid,key=rank)
                        a=w(ix)
                        groups[fixed,tol,constraint,pref].append(dict(i=i,pure=p,chosen=ix,fixed=fixed,limit=tol,fleet=constraint,pref=pref,
                            base=w(p)['extra'],extra=a['extra'],gain=w(p)['extra']-a['extra'],peak_before=w(p)['peak'],peak_after=a['peak'],
                            fleet_before=base,fleet_after=buses[ix]['num'],up=int(buses[ix]['num']>base),down=int(buses[ix]['num']<base),
                            ontime=a['ontime'],shared=a['shared'],co=a['co'],shifted=a['shifted'],delta=a['km']-w(p)['km'],km=a['km'],
                            kgkm=a['kgkm'],orig_km=a['orig_km']))
    totals=[]
    for k,rows in groups.items():
        check(len(rows)==64,'length')
        sums={field:sum(a[field] for a in rows) for field in list(rows[0])[7:]}
        totals.append(dict(zip(list(rows[0])[3:7],k),**sums,pct=5*sums['kgkm']/sums['orig_km'],
            ids=' '.join(str(a['i']) for a in rows if a['gain']),up_id=' '.join(str(a['i']) for a in rows if a['up'])))
    table(out/'summary.csv',totals)
    table(out/'details.csv',[r for rows in groups.values() for r in rows])
    write(out/'schedules.json',buses)
if __name__=='__main__':main(fresh(sys.argv[1]))
