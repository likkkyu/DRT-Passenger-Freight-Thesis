"""Strength of a flexible clock. Keep input offers, the passenger manifest, and all timestamps."""
from flex_probe import *
from attribution import portions
from collections import Counter
def get_runs(*names):
    data_by_id=defaultdict(list)
    for name in names:
        meta=read(HERE/name/'run.json')
        check(meta['jobs']==590 and meta['old']==sha(OLD/'SHA256SUMS'),'source')
        rows=list(map(json.loads,(HERE/name/'trials.jsonl').read_text().splitlines()))
        check(len(rows)==590 and len({(a['i'],tuple(a['orders']),a['k']) for a in rows})==590,'jobs')
        for a in rows:
            check(a['free']==(meta['clock']=='free') and a['steps']==450 and a['seed']==26122291+a['i'],'budget')
            data_by_id[a['i']].append((name,a))
    return data_by_id
def additions():
    z=defaultdict(list)
    for i,name in ((3,'residual_extra'),(32,'residual_d')):
        v=read(OLD/name/f'check_{i}.json')
        z[i].append(('partition',v['paths']))
    for name,a in readruns(['case61'])[61]:
        if a['routes']:z[61].append((name,a['routes']))
    for f in sorted((HERE/'trial_a').glob('*.json'))+sorted((HERE/'escape_a').glob('*.json')):
        w=read(f)
        if w['details']:z[w['i']].append((f.stem,[d['orders'] for d in w['details']]))
    return z
def passenger(s,b,p):
    v=validate(s,b,p,sources=p['cargo'])
    loads={}
    for r in p['original']:
        loads.update(portions(s.e.s,r))
    check(len(loads)==p['shared'] and set(loads)|set(needed(p))==set(b['limits']),'load')
    return dict(shifted=v['shifted'],kgkm=v['loadkm'],co=sum(z['kind']=='concurrent' for z in loads.values()))
def opt(s,b,p,info,src,r,flex):
    parts=verify_free(s,b['limits'],r,needed(p),flex)
    km=p['orig_km']+sum(v['km'] for v in parts)
    late={k:t for v in parts for k,t in v['late'].items()}
    all_late={o:late.get(o,0.) for o in b['limits']}
    return dict(source=src,extra=len(r),shared=p['shared'],km=km,orig_km=p['orig_km'],**info,
        late=all_late,ontime=sum(d<=1e-8 for d in all_late.values()),served=len(all_late),
        order=p['original'],times=p['times'],cargo=parts,work=p['work'],advance=p['advance'],delay=p['delay'],
        locked=all(abs(t[0]-a[6]*60)<1.e-8 for t,a in zip(p['times'],s.pure)),
        changed=sum(u['shift']>1e-7 for u in parts),minutes=sum(u['shift'] for u in parts),
        peak=max((sum(u['depart']<=d['depart']<u['back']+5 for u in parts) for d in parts),default=0))
def pure_key(w):return w['extra'],w['km'],w['source'],[d['orders'] for d in w['cargo']]
def key(w):
    return (w['extra'],-w['shared'],-w['work'],w['km'],w['delay'],w['advance'],[d['orders'] for d in w['cargo']])
def compliant(w,p):
    return w['km']<=p['km']+1.e-8 and all(v<=p['late'][o]+1.e-8 for o,v in w['late'].items())
def main(out,first,free):
    archive=get_runs(first,free)
    extras=additions()
    saved=[]
    agg=defaultdict(list)
    for s,b,g,p,t in dataset():
        info=[passenger(s,b,w) for w in g]
        expected={(needed(w),k) for w in g for k in range(1,min(g[0]['extra'],len(needed(w))//4)+1)}
        for name in (first,free):
            check(expected=={(tuple(a['orders']),a['k']) for label,a in archive[s.i] if name==label},'coverage')
        for arm in ('first','free','union','extended','old_extra'):
            flex=arm not in ('first','old_extra')
            options=defaultdict(list)
            for w in g:options[needed(w)].append(('archive',w['cargo']))
            for label,a in archive[s.i]:
                if (arm in ('first','old_extra') and label==free) or (arm=='free' and label==first):continue
                if not a['details']:continue
                options[tuple(a['orders'])].append((label,[v['orders'] for v in a['details']]))
            if arm in ('extended','old_extra'):
                for label,r in extras[s.i]:
                    if arm=='extended' or label in ('partition','case61'):options[needed({'cargo':r})].append((label,r))
            pool=[]
            for j,w in enumerate(g):
                for label,r in options[needed(w)]:
                    a=opt(s,b,w,info[j],label,r,flex)
                    if a['km']<=g[0]['km']+1e-8 and len(r)+len(w['original'])<=9:pool.append((j,a))
            base=min((a for j,a in pool if j==0),key=pure_key)
            if arm=='old_extra':check(p['extra']==base['extra'] and abs(p['km']-base['km'])<1e-7,'reproduce pure')
            saved.append(dict(i=s.i,arm=arm,group='pure',plan=base))
            eligible=[(j,w) for j,w in pool if compliant(w,base)]
            for fixed in (1,0):
                for limit in (0,3,5,10):
                    j,w=min(((j,w) for j,w in eligible if (not fixed or w['locked']) and w['delay']<=limit+1e-8),key=lambda z:key(z[1]))
                    check(w['extra']<=base['extra'] and w['ontime']>=base['ontime'],'service')
                    row=dict(arm=arm,fixed=fixed,limit=limit,i=s.i,base=base['extra'],extra=w['extra'],gain=base['extra']-w['extra'],
                        base_km=base['km'],km=w['km'],km_delta=w['km']-base['km'],base_on=base['ontime'],ontime=w['ontime'],
                        shared=w['shared'],co=w['co'],shifted=w['shifted'],kgkm=w['kgkm'],orig_km=w['orig_km'],
                        base_moved=base['changed'],moved=w['changed'],base_min=base['minutes'],moved_min=w['minutes'],
                        base_peak=base['peak'],peak=w['peak'],base_source=base['source'],source=w['source'],offer=j)
                    agg[arm,fixed,limit].append(row)
                    saved.append(dict(i=s.i,arm=arm,group='shared',fixed=fixed,limit=limit,offer=j,plan=w))
    stats=[]
    for (arm,fixed,limit),rows in agg.items():
        check(len(rows)==64,'64')
        sums={k:sum(r[k] for r in rows) for k in list(rows[0])[4:-3]}
        stats.append(dict(arm=arm,fixed=fixed,limit=limit,**sums,pct=5*sums['kgkm']/sums['orig_km'],
            faster=sum(r['peak']<r['base_peak'] for r in rows),higher=sum(r['peak']>r['base_peak'] for r in rows),
            ids=' '.join(str(r['i']) for r in rows if r['gain'])))
    table(out/'totals.csv',stats)
    table(out/'detail.csv',[row for rows in agg.values() for row in rows])
    write(out/'solutions.json',saved)
if __name__=='__main__':main(fresh(sys.argv[1]),*sys.argv[2:])
