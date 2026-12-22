"""Cross-check all 260 CPU re-decodes, the old archive and the separately frozen fine-tuning study."""
from protocol import *
import csv
from statistics import mean

out=ROOT/'outputs/wtc_four_20261221/verification'
index=verify_inputs()
rows=[]
seen=set()
for n in SIZES:
    d=dataset(n)
    cfg=config(n)
    seen.update(r['scenario'] for r in d)
    source=read(out/f'n{n}_loaded.json')
    assert source['manifest']==index and source['model']==cfg['model']
    assert source['model']['epoch']=={25:8,50:5,100:10,200:6}[n]
    assert source['config']==cfg['config'] and source['kwargs']==cfg['kwargs']
    assert sha(TIMING/f'times{n}.jsonl')==read(DATA/'index.json')['history']['archive'][str(n)]
    old={a['i']:a for a in map(json.loads,(TIMING/f'times{n}.jsonl').read_text().splitlines()) if a['arm']=='DRL'}
    assert len(old)==ORIGINAL[n]
    for i in range(ORIGINAL[n]):
        a=read(out/'raw'/str(n)/f'{i:03d}.json')
        ref=old[i]
        assert (a['n'],a['i'],a['run_id'],a['scenario'])==(n,i,index,d[i]['scenario'])
        assert a['actions']==ref['actions'] and a['stats']['calls']==ref['calls'] and a['stats']['reference_match']
        b=replay(d[i]['sample'],a['actions'],n,cfg['profile'])
        assert a['audit']==ref['audit']==b
        y=a['independent']
        assert not y['audit']['violations'] and not y['audit']['unfulfilled']
        assert y['audit']['completed']==b['total'] and y['audit']['rejected']==b['unserved']
        assert min(y['completed_per_trip'])>=4 and len(y['completed_per_trip'])==b['trips']<=(n+5)//6
        assert abs(b['objective']-y['cost']['objective'])<1e-5
        row=dict(n=n,i=i,epoch=cfg['model']['epoch'],scenario=a['scenario'],plan=b['plan_sha'],calls=ref['calls'],
                 total=b['total'],pn=b['pn'],passenger=b['passenger'],cn=b['cn'],cargo=b['cargo'],
                 ontime=b['ontime'],trips=b['trips'],min_trip=min(y['completed_per_trip']),
                 margin_seconds=b['margin_secs'],**y['cost_errors'])
        rows.append(row)
    group=[r for r in rows if r['n']==n]
    print(n,len(group),sum(a['total'] for a in group),sum(a['trips'] for a in group),
          min(a['margin_seconds'] for a in group),sum(a['margin_seconds']<.1 for a in group),
          max(a['tensor_vs_route_objective'] for a in group),max(a['tensor_vs_route_raw'] for a in group))
with (out/'matched260.csv').open('w',encoding='utf-8-sig',newline='') as stream:
    writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print('Matched',len(rows),sum(a['trips'] for a in rows),'trips')
path=SUPP/'restart10'
assert read(path/'frozen.json')['source']==config(100)['model']['sha256']
data=list(csv.DictReader((path/'results/all_replayed.csv').open(encoding='utf-8-sig')))
paired=list(csv.DictReader((path/'results/paired.csv').open(encoding='utf-8-sig')))
summary={r['组别']:r for r in csv.DictReader((path/'results/summary.csv').open(encoding='utf-8-sig'))}
allfine={d['scenario'] for d in data}
assert len(allfine)==100 and not allfine&seen
for start in (9,10):
    for key in [f'初训{start}',f'新{start}']:
        keys=[key] if key.startswith('初训') else [key+'_'+str(seed) for seed in (314159,271828,161803)]
        parts=[[r for r in data if r['group']==k] for k in keys]
        assert all(len(g)==100 and {r['scenario'] for r in g}==allfine for g in parts)
        sub=[row for part in parts for row in part]
        assert all(int(r['min_trip'])>=4 and int(r['trips'])<=17 and float(r['min_slack_seconds'])>=0 for r in sub)
        avg=lambda f:mean(float(a[f]) for a in sub)
        vals=dict(总服务率=avg('completed'),客单服务率=100*avg('P')/avg('request_P'),准时货单=avg('timely_F'))
        assert all(abs(float(summary[key][field])-value)<1e-7 for field,value in vals.items())
        print(key,vals)
