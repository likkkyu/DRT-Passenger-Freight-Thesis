"""Independent enumeration of service arrangements within the strict certified subsets.
No rule based on whether cargo travels simultaneously with passengers while generating them.
"""
from replay import *
def routes(s,ref,j,goods,limit):
    a=ref.rows[j];trail=a.seq
    options={}
    def visit(k,active,free,seq,t):
        if t>a.end+Z:return
        if k==len(trail) and not active and not free:
            if t+s.t[seq[-1],0]>a.end+Z:return
            try:v=replay(s,[seq],[a.start])
            except AssertionError:return
            if v.excess>Z:return
            if any(v.p[x][0]<ref.p[x][0]-Z or any(v.p[x][h]>ref.p[x][h]+limit+Z for h in range(3))for x in v.p):return
            punctual=frozenset(x for x,y in v.g.items() if max(y[3:])<=Z)
            key=(punctual,frozenset(v.co))
            if key not in options or options[key][0]>v.dist:options[key]=(v.dist,seq)
            return
        following=([trail[k]] if k<len(trail) else [])+sorted(free)+sorted(x+50 for x in active)
        for x in following:
            start=max(t+s.t[seq[-1] if seq else 0,x],s.w[x,0])
            if x<=50 and start>s.w[x,1]+Z:continue
            if s.p[x] and start>ref.p[(x-1)%50+1][0 if x<=50 else 2]+limit+Z:continue
            live=active
            if s.g[x]>0:live=active|{x}
            if s.g[x]<0:live=active-{x-50}
            visit(k+int(s.p[x]!=0),live,free-{x},seq+[x],start+3)
    visit(0,set(),set(goods),[],a.start)
    return [(set(goods),set(ok),set(co),d,r)for (ok,co),(d,r) in options.items()]
out=fresh()
G=read(E/'model_consistency_20261213/gap.json')
S=read(E/'thesis_review_20261213/shift.json')
rows=[];plans=[]
for x in G:
    if x['tol']!=0:continue
    i=x['scene'];s=sample(i);a=base(s);l=x['lim'];start=[r.start for r in a.rows]
    y,=[u for u in S if u['scene']==i and u['lim']==l and u['mode']=='both']
    orig=replay(s,y['routes'],start)
    sets=[[z for u in t['sets'] for z in routes(s,a,j,u['goods'],l)]for j,t in enumerate(x['trips'])]
    ctr=defaultdict(list)
    for product in itertools.product(*sets):
        goods,ok,co=[set.union(*[r[j]for r in product])for j in range(3)]
        if len(goods)!=sum(len(r[0])for r in product):continue
        info=(len(goods),len(ok),len(co),len(co&ok),-sum(r[3]for r in product),[r[4]for r in product])
        ctr['open'].append(info)
        if goods>=orig.g.keys() and ok>=orig.ok:ctr['preserve'].append(info)
    for label in ['open','preserve']:
        cases=ctr[label];top=max(v[:2]for v in cases)
        if label=='open':assert top==(x['max_count'],x['ontime_at_max'])
        else:assert top[0]==orig.n
        eligible=[v for v in cases if v[:2]==top]
        for name,score in [('least',lambda z:(-z[2],z[4])),('most',lambda z:(z[2],z[3],z[4])),
              ('joint_timely',lambda z:(z[3],z[2],z[4])),('shortest',lambda z:(z[4],z[2]))]:
            n,m,c,u,d,rs=max(eligible,key=score)
            q=replay(s,rs,start)
            assert q.n==n and len(q.co)==c and abs(q.dist+d)<Z
            assert all(b.end<=r.end+Z and b.seq==r.seq for r,b in zip(a.rows,q.rows))
            assert delta(a,q).max()<=l+Z and q.excess<=Z
            row=dict(i=i,b=l,mode=label,rule=name,done=n,ok=m,co=c,co_ok=u,extra=-d-a.dist)
            rows.append(row);plans.append(dict(**row,routes=rs))
write(out,'summary.csv',rows);save(out,'witnesses.json',plans);save(out,'inputs.json',files)
print(len(rows))
