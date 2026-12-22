"""Independent brute-force insertion audit of formal DRL and development. No Route.insert or subset DP."""
from locked import *
from complete import Last
def trial(rs,mode,gone,allowed,c):
    freight={q-rs[j].n:rs[j] for j in gone for q in rs[j].l}
    choices={k:allowed[k]for k in freight}
    todo=sorted(choices,key=lambda k:len(choices[k]))
    def place(m,paths):
        if m==len(todo):return True
        k=todo[m]
        for h in choices[k]:
            r=rs[h];s=paths.get(h,r.r)
            for path in proposals(r,s,k,freight,mode,c):
                if place(m+1,paths|{h:path}):return True
        return False
    return place(0,{})
def proposals(r,s,k,origins,mode,c):
    n=r.n;d=r.d;x=r.x;w=x['time_windows']
    pk=origins[k].t[k];dl=origins[k].t[k+n];c['calls']+=1
    tight=mode.split('_')[1]
    nopax=mode.startswith('empty')
    t=r.dep;u=0
    # Try the new pickup after every stop, with a necessary direct-time check.
    # Earlier-than-first and later-than-last are impossible since neither has slack.
    for i,a in enumerate(s[:-1],1):
        t=max(t+d(u,a),w[a-1][0])+.05;u=a
        b=max(t+d(a,k),w[k-1][0])
        if b>w[k-1][1]+EPS:continue
        if tight in ('early','pick') and b>pk+EPS:continue
        if s[i] in r.t and b+.05+d(k,s[i])>r.t[s[i]]+EPS:continue
        for j in range(i,len(s)):
            path=s[:i]+(k,)+s[i:j]+(k+n,)+s[j:]
            c['paths']+=1
            pax=goods=on=prev=0;clock=r.dep
            for node in path:
                lo,hi=w[node-1];st=max(lo,clock+d(prev,node))
                if node in r.t:
                    if abs(st-r.t[node])>EPS:break
                else:
                    if nopax and pax:break
                    if node<=n:
                        if st>hi+EPS or (tight in ('early','pick') and st>origins[node].t[node]+EPS):break
                    else:
                        origin=origins[node-n]
                        if st>max(hi,origin.t[node])+EPS or (not origin.l[node] and st>hi):break
                        if tight in ('early','drop') and st>origin.t[node]+EPS:break
                on+=1 if node<=n else -1
                goods+=round(x['demand_cargo'][node-1]*20);pax+=round(x['demand_passenger'][node-1]*15)
                if goods>20 or on>6 or pax>15:break
                prev=node;clock=st+.05
            else:yield path

def check(out):
    modes=[a+'_'+b for a in ('allow','empty')for b in ('early','pick','drop','punctual')]
    log=[];cnt=collections.Counter()
    ref={}
    for f in ('cover_a','split_a'):
        for r in rows(D/f/'covers.csv'):
            if r['m']in ('GA','SA'):continue
            key=r['m'],int(r['n']),int(r['i']),r['mode']
            assert r['resource']==r['feasible']
            if r['feasible']=='1':ref.setdefault(key,set()).add(tuple(int(t)-1 for t in r['deleted'].split()))
    for s in (Source(),Last()):
        for tag,n,i,x,plans in s.cases():
            d=dis(x)
            for (m,_),b in plans.items():
                if m in ('GA','SA'):continue
                rs=[Route(x,n,p,d)for p in split(b['actions'],n)if p]
                pure=[j for j,r in enumerate(rs)if not r.mixed]
                hosts=[h for h,r in enumerate(rs)if r.mixed]
                loose={}
                for j in pure:
                    for a in rs[j].l:
                        k=a-n
                        loose[k]=[h for h in hosts if next(proposals(rs[h],rs[h].r,k,{k:rs[j]},'allow_punctual',cnt),None)]
                for mode in modes:
                    av={k:[h for h in loose[k] if next(proposals(rs[h],rs[h].r,k,{k:rs[j]},mode,cnt),None)]for j in pure for k in (a-n for a in rs[j].l)}
                    cand=[j for j in pure if all(av[a-n]for a in rs[j].l)]
                    sol=set()
                    for num in range(1,len(cand)+1):
                        for gone in itertools.combinations(cand,num):
                            if trial(rs,mode,gone,av,cnt):sol.add(gone)
                    assert sol==ref.pop((m,n,i,mode),set()),(m,n,i,mode,sol)
                    log.append(dict(n=n,i=i,m=m,mode=mode,pure=len(pure),pass_screen=len(cand),subsets=len(sol),best=max(map(len,sol),default=0)))
            d.cache_clear()
    assert not ref
    table(out/'verified.csv',log);(out/'checks.json').write_text(json.dumps(cnt,indent=1));print(len(log),cnt)
if __name__=='__main__':check(fresh())
