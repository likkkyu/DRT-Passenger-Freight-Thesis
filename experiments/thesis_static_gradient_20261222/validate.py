"""Join independent masks and backward passes, compare memberships and verify the reference experiment."""
from directions import *
import collections,hashlib,gzip
def h(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def load(path):
    with path.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def main(out):
    E=D.parent;R=E.parent
    root=E/'wtc_four_20261221/frozen';ix=read(root/'index.json')
    source={s.split('  ',1)[1]:s.split('  ',1)[0] for s in (E/'static_lineage_audit_20261221/sources.sha256').read_text().splitlines()}
    assert h(root/'index.json')==source[str((root/'index.json').relative_to(R))]
    old=R/'outputs/wtc_autodl_split_20261221/progress_1222_1556'
    outcomes=load(old/'all_individual_runs.csv')
    assert len(outcomes)==len({(r['n'],r['i'],r['method'],r['repeat'])for r in outcomes})==8800
    splits=[];variants=[];examples=[];verify=[]
    for n in (100,200):
        s=D/f'split{n}';cs=D/f'check{n}'
        assert read(s/'code.json')==read(cs/'code.json')
        rows=load(s/f'fingerprints{n}.csv')
        ids=collections.defaultdict(list)
        for row in rows:
            assert int(row['n'])==n and int(row['j'])==len(ids[row['pool']])
            ids[row['pool']].append(row['id'])
        assert len(ids)==16
        assert ids['valid'][:len(ids['calibration'])]==ids['calibration']
        assert all(len(ids[name])==len(set(ids[name]))for name in ids)
        assert all(ids[f'train{i}']==read(s/f'epoch{i}.json')for i in range(1,11))
        f=root/f'n{n}.jsonl.gz'
        assert h(f)==ix['inputs'][str(f.relative_to(R))]==read(s/'source.json')[str(n)]['formal']
        with gzip.open(f)as stream:
            demand={v['i']:v for v in map(json.loads,stream)}
        assert set(demand)==set(range(-1,200))
        for z in demand.values():
            assert hashlib.sha256(json.dumps(z['sample'],sort_keys=True).encode()).hexdigest()==z['scenario']
        for row in outcomes:
            if int(row['n'])==n:
                assert int(row['i'])>=0 and demand[int(row['i'])]['scenario']==row['scenario']
        assert collections.Counter(int(v['i'])for v in outcomes if int(v['n'])==n)=={i:11 for i in range(200)}
        for e in ([9,10]if n==100 else [6,7,8,10]):
            it=sum((ids[f'train{k}']for k in range(1,e+1)),[])
            splits.append(dict(n=n,epochs=e,planned=len(it),unique=len(set(it)),
                **{a:len(set(it)&set(ids[a]))for a in ['calibration','valid','gradient','dev','formal','warmup']}))
        acts=D/f'act{n}';assert read(acts/'code.json')==read(s/'code.json')
        events=load(acts/'events.csv')
        groups=collections.defaultdict(list)
        for v in events:
            groups[int(v['e']),int(v['i']),int(v['draw'])].append(v)
        data=load(acts/'cases.csv')
        assert len(data)==len(set((v['e'],v['i'],v['draw'])for v in data))==72
        for v in data:
            i=int(v['i']);e=int(v['e']);j=int(v['draw']);b=int(v['b'])
            assert 0<=i<18 and b==i//3
            prior=read(cs/f'e{e}_{b}.json')['rolls'][j]['records'][i%3]
            assert prior['id']==ids['gradient'][i]
            group=groups[e,i,j]
            assert len(group)==len(set(w['order']for w in group))==int(v['rejected'])==prior['rejected_orders']
            assert sum(int(v[k])for k in ['station_option','depot_option','forced_way','forced_depot'])==len(group)
            assert int(v['rejected'])+float(v['done'])+float(v['pending'])==n
            rate=int(v['rate']);assert rate==(500 if not j else 620)
            diff=float(v['changed'])-prior['J']-(rate-575)*len(group)
            assert abs(diff)<.04
            verify.append(dict(n=n,e=e,i=i,draw=j,cost_residual=diff,steps=len(prior['actions'])))
        for e in sorted(set(int(v['e'])for v in data)):
            rows=[v for v in data if int(v['e'])==e]
            assert len(rows)==36
            info=read(cs/f'info{e}.json')
            assert info['steps']==[e*342] and info['profile']['graph_size']==n
            tail=read(cs/f'e{e}_6.json')['rolls'][0]
            assert tail['records'][0]['id']==ids['gradient'][18] and tail['norm']==0
            faults=collections.Counter(r['strict']for r in rows)
            rec={k:sum(int(float(r[k])) for r in rows)for k in ('done','pending','rejected','passengers','forced_depot','forced_way','station_option','depot_option')}
            variants.append(dict(n=n,e=e,trajectories=len(rows),passed=faults['pass'],**rec))
            for reason,count in faults.items():examples.append(dict(n=n,e=e,reason=reason,count=count))
    table(out/'splits.csv',splits);table(out/'mask.csv',variants);table(out/'strict.csv',examples);table(out/'review.csv',verify)
    print('matched',len(verify),'max cost residual',max(abs(r['cost_residual'])for r in verify))
    print(variants)
if __name__=='__main__':
    q=D/sys.argv[1];assert q.parent==D;q.mkdir();main(q)
