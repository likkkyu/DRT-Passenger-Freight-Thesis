"""Recheck completed and interim AutoDL milestones against the Mac development pool."""
import csv,sys
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'wtc_shared_decoder_20261221'))
from experiment import read,sha,config,CAL,replay,digest
folder=Path(sys.argv[1]).resolve()
plan=read(folder/'plan.json')
sid=sha(folder/'plan.json')
assert sid==sha(here.parents[1]/'outputs/wtc_scip_time_20261221/plan.json')
out=[]
for n in plan['sizes']:
    path=CAL/f'data_{n}.json'
    assert sha(path)==plan['files'][path.name]
    profile=config(n)['profile']
    for i,row in enumerate(read(path)):
        for mode in plan['methods']:
            path=folder/'raw'/f'{n}_{i}_{mode}.json'
            final=path.exists()
            if not final:path=path.with_suffix('.live')
            if not path.exists():continue
            r=read(path)
            assert (r['plan'],r['n'],r['i'],r['mode'],r['test'])==(sid,n,i,mode,False)
            assert r['scenario']==digest(row['sample'])==plan['case_refs'][f'{n}_{i}']['scenario']
            for k,v in r['marks'].items():
                q=r['trace'][v['index']]
                assert q['s']<=v['s']<=int(k)
                a=replay(row['sample'],q['actions'],n,profile)
                assert abs(a['objective']-q['obj'])<.02
                out.append(dict(n=n,i=i,mode=mode,final=final,cut_s=int(k),sample_s=v['s'],
                    found_s=q['s'],objective=q['obj'],dual=v['dual'],gap_ratio=v['gap'],nodes=v['nodes'],
                    optimal=v['optimal'],served=a['total'],passenger=a['passenger'],cargo=a['cargo'],
                    rate=a['total']/n,scenario=r['scenario']))
if out:
    with (folder/'checkpoints.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(sorted(out,key=lambda r:(r['n'],r['i'],r['mode'],r['cut_s'])))
print(len(out),'milestones verified')
