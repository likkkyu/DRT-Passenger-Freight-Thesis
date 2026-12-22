"""Seal the development-only instances and timing protocol before any runs."""
from pathlib import Path
import sys,math
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'wtc_shared_decoder_20261221'))
from experiment import read,write,sha,verify_inputs,CAL,ROOT,DEST,dataset,digest,config,stamp,seeds,pilot
previous=read(ROOT/'outputs/wtc_scip_20261221/spec.json')
assert verify_inputs()==previous['inputs'] and sha(DEST/'manifest.json')==previous['batch']
dev=read(CAL/'manifest.json')
pool={x['scenario'] for n in (25,50,100,200) for x in dataset(n)}
assert len(pool)==804
folder=Path(sys.argv[1]).resolve()
folder.mkdir(exist_ok=True,parents=True)
refs={}
for n in [25,50]:
    file=CAL/f'data_{n}.json'
    assert sha(file)==dev['files'][str(n)]
    data=read(file)
    assert len(data)==4
    for i,row in enumerate(data):
        sample=row['sample']
        assert row['n']==n and row['i']==i and digest(sample)==row['scenario'] and row['scenario'] not in pool
        pool.add(row['scenario'])
        assert all(max(w[0],10)<=15.95 and w[0]<=w[1] for w in sample['time_windows'])
        for j in range(n):
            if sample['node_type'][j]:
                last=sample['time_windows'][j][1]+.05+min(70/60,math.dist(sample['loc'][j],sample['loc'][j+n])*.4+.5)
                assert min(last,15.95)<=sample['time_windows'][j+n][1]
        a,b=[read(CAL/'raw'/str(n)/f'{i}_{m}.json') for m in ('GA','SA')]
        assert a['trace'][0][1:]==b['trace'][0][1:]
        assert a['init_sha']==b['init_sha']==digest(pilot.initial(n,seeds(n,i,0,'GA',True)[0]))
        refs[f'{n}_{i}']=dict(scenario=row['scenario'],first=a['trace'][0][1:],init=a['init_sha'])
    (folder/file.name).write_bytes(file.read_bytes())
for name in ('timed.py','queue_time.py'):
    (folder/name).write_bytes((here/name).read_bytes())
plan=dict(created=stamp(),sizes=[25,50],cases=4,methods=['common','no_route'],workers=4,seed=1234,threads=1,
          case_refs=refs,original_budget={'25':115,'50':190},cutoffs=[115,190,600,1800,3600,5400,7200],
          memory_mb=3800,source=previous['sources'],old_batch=previous['batch'],dev=sha(CAL/'manifest.json'),
          files={f:sha(folder/f) for f in ['timed.py','queue_time.py','data_25.json','data_50.json']},
          scope='independent development only; both have all-reject fallback; common pays for first GA/SA decode; wall includes build; last on-time bound sample only')
write(folder/'plan.json',plan)
print(sha(folder/'plan.json'))
