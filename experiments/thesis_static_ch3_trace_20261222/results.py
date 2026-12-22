from stage import *
def records(n):
    return [json.loads(line)for line in (HERE/(n+'.jsonl')).read_text().splitlines()]
def process(out):
    rd=data();xs=[matrix(x) for x in rd]
    runs=records('policies_b/raw');fix=records('policies_b/guard');strict=records('strict_a/actions')
    key=lambda z:(z['i'],z['seed'],z['role'])
    raw={key(z):z for z in runs};guard={key(z):z for z in fix}
    assert len(raw)==len(runs)==288 and set(guard)=={k for k,z in raw.items() if z['loop']}
    assert len(strict)==len({key(r)for r in strict})==192
    assert len([z for z in raw.values() if 'error'in z])==1
    obs=[];fail=[];local=[];status={}
    def enrich(r,label):
        i,seed,role=key(r)
        if 'error'in r:
            fail.append(dict(i=i,seed=seed,role=role,label=label,error=r['error']));return
        s=xs[i];q,m=audit(s,r['paths'])
        status[label,i,seed,role]=q
        pre={v for v in r['act'] if 1<=v<=50}
        dropped=pre-(q.p.keys()|q.g.keys())
        assert len(dropped)==r['force'] and identity(rd[i])==r['hash'] and m['served']==r['done']
        expected=m['J']+175*r['unhandled']
        obs.append(dict(i=i,seed=seed,role=role,label=label,**m,force=r['force'],forced_p=sum(int(s.p[v]>0) for v in dropped),
            reject=r['reject'],unhandled=r['unhandled'],tensor=r['J'],gap=r['J']-expected))
        if label=='narrow':assert q.excess<1e-7 and not r['unhandled']
        if label=='raw' and role=='best':
            assert q.rs==read(P/f'road_results/scene_{i:03}.json')[str(seed)]['initial']['routes']
        if label=='guard' and key(r) in guard:
            prev=raw[key(r)]
            assert q.rs[:len(prev['paths'])]==prev['paths']
            bef=status['raw',i,seed,role]
            local.append(dict(i=i,seed=seed,role=role,prior=prev['done'],unhandled=prev['unhandled'],served=q.done,
                pax=len(q.p)-len(bef.p),goods=q.n-bef.n,ok=len(q.ok)-len(bef.ok),km=q.dist-bef.dist,trips=q.trips-bef.trips,
                dropped=r['force']-prev['force'],rejected=r['reject']-prev['reject']))
    for z in runs:enrich(z,'raw')
    for k,z in raw.items():enrich(guard.get(k,z),'guard')
    for z in strict:enrich(z,'narrow')
    table(out/'policy.csv',obs);table(out/'errors.csv',fail);table(out/'noop.csv',local)
    a=pd.DataFrame(obs);assert a.gap.abs().max()<.03,a.gap.abs().max()
    counts=['served','pax','goods','timely','trips','force','forced_p','reject','unhandled']
    print(a.groupby(['label','role'])[counts].sum().to_string())
    dep=[]
    for r in obs:
        i=r['i'];k=(i,r['seed'],r['role'])
        if r['label']!='narrow':continue
        q=status['narrow',*k];u=status.get(('guard',*k))
        if not u or q.rs!=u.rs:
            dep.append(dict(i=i,seed=r['seed'],role=r['role'],old=u.done if u else '',new=q.done))
    table(out/'different.csv',dep);print('changed',dep[:8],len(dep))
    metrics=['served','pax','goods','timely','trips','km','fleet','J','wait','ride','co','late']
    estimates=[]
    def contrast(tag,left,right):
        assert set(left.index)==set(right.index)
        for k in metrics:
            d=left[k]-right[k]
            assert not d.isna().any()
            center,lo,hi=ci(d)
            estimates.append(dict(contrast=tag,k=k,n=len(d),a=left[k].mean(),b=right[k].mean(),diff=center,lo=lo,hi=hi,
                pos=int((d>1e-7).sum()),neg=int((d< -1e-7).sum())))
    def policy(group,role,nonfail=False):
        c=a.query("label==@group and role==@role")
        if nonfail:c=c[c.i!=16]
        assert set(c.groupby('i').size())=={3}
        return c.groupby('i')[metrics].mean()
    r=pd.read_csv(HERE/'archived_a/routes.csv').query("pool=='road'")
    for label in ['raw','guard','narrow']:
        contrast(label+'_selection_vs_pre',policy(label,'best',label!='narrow'),policy(label,'init',label!='narrow'))
        if label!='narrow':contrast(label+'_selection_vs_last',policy(label,'best'),policy(label,'last'))
    def hist(arm,t):
        return r.query('family==@arm and stage==@t').groupby('i')[metrics].mean()
    for arm in ['deadline','passenger','slack','neural']:
        contrast(arm+'_search',hist(arm,'final'),hist(arm,'initial'))
        if arm!='neural':
            for tag in ['initial','final']:contrast('net_vs_'+arm+'_'+tag,hist('neural',tag),hist(arm,tag))
    table(out/'contrasts.csv',estimates)
    print('max gap',a.gap.abs().max())
if __name__=='__main__':process(start())
