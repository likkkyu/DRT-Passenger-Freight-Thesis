"""Reopen merged original-route variants for finalists. Keep the same extra trips."""
from fleet import *
from collections import defaultdict

def original_variants(s,ids):
    pool=[]
    def visit(j,left):
        if j==s.k:
            if not left:
                yield tuple(pool)
            return
        for r in s.b['groups'][j]:
            cargo=s.goods.intersection(r)
            if cargo<=left:
                pool.append(tuple(r))
                yield from visit(j+1,left-cargo)
                pool.pop()
    yield from visit(0,ids)

def reopen(out):
    wins=defaultdict(list)
    with (D/'paths_a/records.jsonl').open() as f:
        for v in map(json.loads,f):
            wins[v['i']].append(v)
    totals=[]
    details=[]
    all_plans=[]
    for i,b,e in load():
        if i not in wins:
            continue
        s=Case(i,b,e)
        ref=diagnose(s,s.ref,5)
        seen=set()
        for w in wins[i]:
            mask=s.goods.intersection(k for r in w['routes'][:s.k] for k in r)
            extra=tuple(sorted(tuple(r) for r in w['routes'][s.k:]))
            for orig in original_variants(s,mask):
                key=w['optional'],orig,extra
                if key in seen:continue
                seen.add(key)
                rs=orig+extra
                score=s.verify(rs,record_exception=True)
                fleet_stats=diagnose(s,rs,5)
                z=dict(i=i,optional=w['optional'],strict=score['strict'],max_delay=score['max_delay'],
                    K=score['added'],H=score['shared'],km=score['km'],work=score['work'],util=score['util'],
                    original_km=score['original_km'],delivery=score['total'],punctual=score['ontime'],
                    delta_fleet=fleet_stats['all_vehicles']-ref['all_vehicles'],**fleet_stats)
                details.append(z)
                all_plans.append(dict(**z,routes=rs))
        for opt in sorted({w['optional'] for w in wins[i]}):
            group=[r for r in details if r['i']==i and r['optional']==opt]
            strict=[r for r in group if r['strict']=='ok']
            good=lambda f:sum(f(r) for r in strict)
            row=dict(i=i,optional=opt,unique=len(group),strict=len(strict),zero=good(lambda r:r['max_delay']<=EPS),
                three=good(lambda r:r['max_delay']<=3+EPS),fixed=good(lambda r:r['changed_start']==0),
                no_earlier=good(lambda r:r['early_start']==0),connections=good(lambda r:not r['breaks']),
                fewer_vehicles=good(lambda r:r['delta_fleet']<0),improve_util=good(lambda r:r['util']>s.base['util']),
                stable_fleet=good(lambda r:r['only_original']<=r['base']),
                min_early=min(r['earliest_shift'] for r in strict),
                min_time=min(r['max_delay'] for r in strict))
            totals.append(row)
            print(row)
    table(out/'routes.csv',details)
    table(out/'summary.csv',totals)
    write(out/'plans.json',all_plans)

def compare(out):
    with (D/'verify_b/delivered.csv').open(encoding='utf-8-sig') as f:
        rows=list(csv.DictReader(f))
    totals=[]
    for arm in sorted({r['method'] for r in rows}):
        for keep56 in [True,False]:
            group=[r for r in rows if (keep56 or int(r['i'])!=56) and r['method']==arm]
            avg={k:fmean(float(r[k]) for r in group) for k in ('shared','added','ontime','total','util','co','direct_util','work','original_km','pure_km','km','saved','ref','valid')}
            totals.append(dict(method=arm,include_56=int(keep56),scenes=len(group)//3,
                zero=sum(float(r['max_delay'])<=EPS for r in group),
                three=sum(float(r['max_delay'])<=3+EPS for r in group),
                later=sum(float(r['max_delay'])>EPS for r in group),
                shifted=sum(int(r['moved_off'])>0 for r in group),
                pooled_util=sum(float(r['util'])*float(r['original_km']) for r in group)/sum(float(r['original_km']) for r in group),**avg))
    table(out/'arms.csv',totals)

if __name__=='__main__':
    out=folder(sys.argv[1])
    compare(out)
    reopen(out)
