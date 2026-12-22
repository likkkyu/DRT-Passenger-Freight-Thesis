from replay import *
out=fresh()
def violations(s,rs,study,label):
    q=replay(s,rs)
    for j,r in enumerate(q.rows):
        def record(criterion,k,d):
            if d>Z:problems.append(dict(study=study,i=s.i,arm=label,trip=j+1,criterion=criterion,id=k,seconds=60*d))
        record('duration',0,r.end-r.start-180);record('end',0,r.end-360)
        for k,(v,ride,t,u) in q.p.items():
            if u!=j:continue
            record('pickup',k,v-s.w[k,1])
            record('ride',k,ride-min(70,30+s.t[k,k+50]))
        for k in r.g:record('collect',k,q.g[k][-1])
problems=[]
for i in range(128):
    s=sample(i)
    x=read(MATCH/f'instance_{i:03}.json')
    for k in ['separated','shared']:
        violations(s,restore(x['matched'][k]['routes'],x['matched_orders']),'4-4',k)
    for seed in [1234,4321,8765]:
        z=read(ROAD/f'road_native_formal_test_v1_neural_lns3s_model{seed}_search1234/instance_{i:03}.json')
        violations(s,z['neural']['routes'],'DRL',seed)
for x in read(E/'ch4_factorial_20261211/runs.json'):
    s=sample(x['scene']);violations(s,x['routes'],'4-6',f"{x['add']}_{x['reorder']}")
    d=delta(base(s),replay(s,x['routes']))
    for k,v in zip(sorted(base(s).p),d):
        if v[0]>5+Z:problems.append(dict(study='4-7',i=s.i,arm=f"{x['add']}_{x['reorder']}",trip=base(s).p[k][-1]+1,criterion='relative_pickup',id=k,seconds=60*(v[0]-5)))
for x in read(E/'ch4_20261210/joint.json'):
    violations(sample(x['scene']),x['routes'],'4-2 independent',f"{x['b']}_{x['h']}")
write(out,'strict.csv',problems)
G=read(E/'model_consistency_20261213/gap.json')
S=read(E/'thesis_review_20261213/shift.json')
R=read(D/'keep_a/plans.json')
limits=[];repaired=[];sample_rows=[]
for x in G:
    if x['tol']!=0:continue
    i=x['scene'];l=x['lim'];s=sample(i);a=base(s)
    st=[r.start for r in a.rows]
    y,=[w for w in S if w['scene']==i and w['lim']==l and w['mode']=='both']
    q=replay(s,y['routes'],st)
    sets=[]
    for group in itertools.product(*[[set(u['goods'])for u in r['sets']]for r in x['trips']]):
        union=set.union(*group)
        if len(union)==sum(map(len,group)):sets.append(union)
    best=max(map(len,sets))
    cap=max(len(v)for v in sets if v>=q.g.keys())
    limits.append(dict(i=i,b=l,prior=q.n,top=best,keep_all=cap,min_dropped=min(len(q.g.keys()-v)for v in sets if len(v)==best)))
    for mode,old in [('seq',q),('enum',replay(s,x['witness'],st))]:
        source,=[w for w in G if w['scene']==i and w['lim']==l and w['tol']==T]
        if mode=='enum':old=replay(s,source['witness'],st)
        raw,=[w for w in R if w['i']==i and w['b']==l and w['base']==mode and w['drop']==l]
        flag=delta(a,old)[:,2].max()>l+Z or old.excess>Z or delta(a,old)[:,:2].max()>l+Z or any(u.end>v.end+Z for u,v in zip(old.rows,a.rows))
        v=replay(s,raw['routes'],st) if flag else old
        assert v.excess<=Z and all(r.seq==o.seq and r.end<=o.end+Z for r,o in zip(v.rows,a.rows))
        assert old.g.keys()==v.g.keys() and all(max(v.g[k][3:])<=max(old.g[k][3:])+Z for k in v.g)
        assert delta(a,v)[:,0].min()>=-Z and delta(a,v).max()<=l+Z
        if flag:repaired.append(dict(mode=mode,i=i,b=l,before=old.rs,after=v.rs,depart=st))
        sample_rows.append(dict(mode=mode,i=i,b=l,changed=int(flag),goods=v.n,timely=len(v.ok),
            km=v.dist-old.dist,co_before=len(old.co),co_after=len(v.co),
            prior=delta(a,old)[:,2].max(),after=delta(a,v)[:,2].max(),
            first_id=' '.join(map(str,sorted(v.g))),max_up=delta(a,v)[:,0].max(),max_ride=delta(a,v)[:,1].max(),
            max_ret_change=max(u.end-t.end for t,u in zip(a.rows,v.rows))))
write(out,'upper.csv',limits);write(out,'protected.csv',sample_rows);save(out,'changed.json',repaired)
save(out,'inputs.json',files)
print(Counter((k['study'],k['criterion']) for k in problems))
print([(r['mode'],r['i'],r['b']) for r in repaired])
print([r for r in limits if r['top']!=r['prior']])
