"""Post-run analysis. One statistical unit per input. This never decodes an action."""
from experiment import *
import math,itertools
sys.path.insert(0,str(E/'thesis_pair_20261221'))
from sharing import classify
from capacity_use import use,ratios
from inspect_trips import cargo
from model import evaluate,Invalid
from engine import references
def read(p):return json.loads(p.read_text())
def table(p,rows):
    with p.open('x',encoding='utf-8-sig',newline='')as f:
        w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
def check(inp,groups):
    manifest=read(inp/'manifest.json')
    assert all(sha(E/k)==v for k,v in manifest['hashes'].items())
    items={}
    for n in W:
        m=manifest['inputs'][str(n)];p=inp/f'n{n}.pt'
        assert sha(p)==m['sha']
        xs=torch.load(p,map_location='cpu',weights_only=True)
        assert list(map(identity,xs))==m['ids']
        items[n]=[plain(x)for x in xs]
    index={};cases=[];fail=[]
    for indexno,base in enumerate(groups):
        meta=read(base/'meta.json')
        assert meta['worker']==indexno and meta['threads']==1 and meta['manifest']==sha(inp/'manifest.json')
        assert read(base/'done.json')['count']==len(list(base.glob('r*.json')))==32
        for path in sorted(base.glob('r*.json')):
            z=read(path);n,e,i,v=[z[k]for k in ('n','e','i','variant')]
            k=n,e,i,v
            assert k not in index and (e,v)==sets(n,i)[z['slot']] and i%3==indexno and i<12
            assert z['id']==manifest['inputs'][str(n)]['ids'][i]
            x=items[n][i];t=z['trace'];g=z['stats']
            assert g['peak']<=2000 and g['visits']>=g['lazy']['search_nodes'] and not g['guard']['failed_recoveries']
            if v=='base':assert g['visits']==g['lazy']['search_nodes']
            if z['error']:
                fail.append(dict(n=n,e=e,i=i,v=v,error=z['error']))
                continue
            seq,=t['actions'];r,=t['rows'];spec=Scenario(n,(n+5)//6)
            val=evaluate(x,seq,spec)
            assert all(json.loads(json.dumps(item))==r[name]for name,item in val.items())
            assert references(seq,x,spec,val)==r['scorer']=='native+referee' and r['verified']
            metrics={field:r[field]for field in ('pax','cargo','cargo_ontime','cargo_late_min','pax_rejected','cargo_rejected','trips','km','energy_kwh')}
            capacity=use(x,n,dict(actions=seq,**r))
            share=classify(x,n,dict(actions=seq,**r))
            assert share['mixed_trips']+share['pax_only_trips']==capacity['trips_with_pax']
            pd={int(j)for j in r['ride_minutes']};cd,ok=cargo(x,seq,n)
            assert pd|cd|set(r['rejected_ids'])==set(range(1,n+1))
            assert len(pd)+len(cd)+r['rejected']==n
            row=dict(n=n,e=e,i=i,v=v,slot=z['slot'],case=z['id'],elapsed=z['elapsed'],cpu=z['cpu'],within60=int(z['elapsed']<=60),
                visits=g['visits'],calls=g['queries'],bound=g['bound'],uncertified=g['lazy']['uncertified'],verification_fail=g['lazy']['verification_failures'],
                total=len(pd)+len(cd),**metrics,**share,**capacity,**ratios(capacity))
            index[k]=(row,seq,pd,cd,ok)
            cases.append(row)
    return index,cases,fail
def run(inp,out,groups):
    out.mkdir()
    idx,cases,fail=check(inp,groups)
    save(out/'failures.json',fail)
    table(out/'routes.csv',cases)
    assert not fail and len(idx)==96
    totals=[];pairs=[];diff=[];decision=[]
    rng=np.random.default_rng(261222732)
    for n,(r,c) in W.items():
        pick=rng.integers(12,size=(10000,12))
        for e,v in itertools.product((r,c),('base','prune')):
            rows=[idx[n,e,i,v][0]for i in range(12)]
            sums={k:sum(x[k]for x in rows) for k in rows[0] if k not in ('n','i','slot','v','e','case','utilization_pct','simultaneous_pct')}
            totals.append(dict(n=n,e=e,v=v,cases=len(rows),**sums,**ratios(sums),mean_s=sums['elapsed']/12,mean_cpu=sums['cpu']/12,
                max_s=max(y['elapsed']for y in rows),service=100*sums['total']/(n*12)))
        for e1,v1,e2,v2 in [(r,'base',r,'prune'),(c,'base',c,'prune'),(r,'base',c,'base'),(r,'prune',c,'prune')]:
            tag=dict(n=n,first=f'{e1}_{v1}',second=f'{e2}_{v2}')
            sub=[]
            for i in range(12):
                a,u,pa,ca,oa=idx[n,e1,i,v1];b,w,pb,cb,ob=idx[n,e2,i,v2]
                assert a['case']==b['case']
                row={k:b[k]-a[k] for k in a if k not in ('n','i','slot','v','e','case')}
                if u==w:assert all(row[k]==0 for k in list(row)[list(row).index('total'):])
                j=next((k for k,(x,y)in enumerate(itertools.zip_longest(u,w))if x!=y),None)
                assert row['cargo_ontime']==len(ob-oa)-len(oa-ob)
                sub.append(dict(**tag,i=i,changed=int(u!=w),first_index=j,lost_pax=len(pa-pb),gain_pax=len(pb-pa),
                    lost_cargo=len(ca-cb),gain_cargo=len(cb-ca),lost_on=len(oa-ob),gain_on=len(ob-oa),**row))
            pairs.extend(sub)
            total=lambda k:sum(x[k]for x in sub)
            service=all(total(k)>=0 for k in ('pax','total','cargo_ontime'))
            operating=service and total('trips')<=0 and total('lost_pax')==0 and any(total(k)!=0 for k in ('pax','total','cargo_ontime','trips'))
            decision.append(dict(**tag,changed=total('changed'),service=service,operating=operating,
                **{k:total(k)for k in ('lost_pax','gain_pax','pax','cargo','total','cargo_ontime','trips','overlap_cargo','cargo_only_trips','km','visits','bound','elapsed','cpu')}))
            for k in sub[0]:
                if k in (*tag,'i','first_index'):continue
                vals=np.array([u[k]for u in sub],dtype=float)
                low,high=np.quantile(vals[pick].mean(axis=1),[.025,.975])
                diff.append(dict(**tag,metric=k,mean=vals.mean(),low=low,high=high,negative=int((vals<0).sum()),equal=int((vals==0).sum()),positive=int((vals>0).sum())))
    for name,rows in [('totals',totals),('pairs',pairs),('contrasts',diff),('decisions',decision)]:table(out/(name+'.csv'),rows)
if __name__=='__main__':run(*[P/v for v in sys.argv[1:3]],[P/v for v in sys.argv[3:]])
