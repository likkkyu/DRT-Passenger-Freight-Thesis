import sys,gzip,math,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'wtc_shared_decoder_20261221'))
from experiment import *
from formal_worker import check_files
import scip_selective as milp
out=Path(sys.argv[1]).resolve()
plan=read(DEST/'manifest.json')
check_files(plan)
assert verify_inputs()==plan['inputs']
cfg=read(DATA/'index.json')
spec=dict(batch=sha(DEST/'manifest.json'),inputs=plan['inputs'],budgets=plan['budgets_s'],cases=100,seed=1234,
          files={},checks={},sources={},sample='first 100 frozen records plus development 0 separately')
for path,h in {**cfg['inputs'],**plan['code']}.items():
 if path.endswith(('.py','.json')):spec['sources'][path]=h
for n in SIZES:
 rows=dataset(n)[:100]
 dev=read(CAL/f'data_{n}.json')[0]
 assert sha(CAL/f'data_{n}.json')==read(CAL/'manifest.json')['files'][str(n)]
 assert dev['scenario'] not in [r['scenario'] for r in rows]
 assert all(r['i']==i for i,r in enumerate(rows))
 c=config(n)['config'];p=config(n)['profile']
 assert p['num_vehicles']==(n+5)//6 and c['ALPHA_REJECT']==575
 margin=100;cnt=0;gap=0
 for row in rows+[dev]:
    s=row['sample'];tw=s['time_windows']
    assert all(t[0]<=15.95 and t[0]<=t[1] for t in tw)
    for i in range(n):
        if s['node_type'][i]:
            latest=min(15.95,tw[i][1]+.05+min(70/60,math.dist(s['loc'][i],s['loc'][i+n])*.4+.5))
            margin=min(margin,tw[i+n][1]-latest)
            cnt+=1
    if n==25 and row is not dev:
        for file in (DEST/'raw/25').glob(f"{row['i']:03d}_*.json"):
            rec=read(file)
            assert rec['scenario']==row['scenario'] and rec['run_id']==spec['batch']
            if rec['best']:
                gap=max(gap,abs(milp.scalar_cost(s,rec['best']['actions'],c,p)['objective']-rec['best']['score']))
 assert margin>=-1e-8 and gap<.02,(n,margin,gap)
 ref=read(CAL/'raw'/str(n)/'0_GA.json')
 spec['checks'][n]=dict(passengers=cnt,margin_s=margin*3600,local_gap=gap,init=ref['init_sha'],first=ref['trace'][0][1:])
 f=out/f's{n}.gz'
 with gzip.open(f,'wt') as stream:json.dump(dict(dev=dev,formal=rows),stream)
 spec['files'][f.name]=sha(f)
 print(n,spec['checks'][n])
write(out/'spec.json',spec)
