"""Freeze 20 common test scenarios per scale and four independent pilot cases."""
from pathlib import Path
import sys
import shutil
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'wtc_shared_decoder_20261221'))
from experiment import ROOT,CAL,DEST,read,write,sha,dataset,config,pilot,digest,seeds,verify_inputs,stamp

out=Path(sys.argv[1]).resolve()
out.mkdir(parents=True,exist_ok=False)
source=read(ROOT/'outputs/wtc_scip_20261221/spec.json')
assert verify_inputs()==source['inputs'] and sha(DEST/'manifest.json')==source['batch']
assert all(sha(ROOT/k)==v for k,v in source['sources'].items())
cal=read(CAL/'manifest.json')
refs={}
all_formal=set()
all_dev=set()
for n in (25,50,100,200):
    frozen=dataset(n)
    assert len(frozen)==201
    all_formal.update(x['scenario'] for x in frozen)
    formal=frozen[:20]
    assert [x['i'] for x in formal]==list(range(20))
    devfile=CAL/f'data_{n}.json'
    assert sha(devfile)==cal['files'][str(n)]
    dev=read(devfile)[0]
    a,b=[read(CAL/'raw'/str(n)/f'0_{m}.json') for m in ('GA','SA')]
    assert a['trace'][0][1:]==b['trace'][0][1:]
    assert a['init_sha']==b['init_sha']==digest(pilot.initial(n,seeds(n,0,0,'GA',True)[0]))
    refs[str(n)]=dict(scenario=dev['scenario'],init=a['init_sha'],first=a['trace'][0][1:])
    all_dev.add(dev['scenario'])
    write(out/f'data_{n}.json',dict(development=[dev],formal=formal))
assert len(all_formal)==804 and len(all_dev)==4 and not all_dev&all_formal
for name in ('solve.py','supervise_long.py'):
    shutil.copyfile(HERE/name,out/name)
shutil.copyfile(HERE.parent/'wtc_scip_strengthened_20261221/strengthened.py',out/'strengthened.py')
plan=dict(sealed=stamp(),sizes=[25,50,100,200],formal_per_size=20,solver_seconds=7200,seed=1234,threads=1,
          max_workers=4,cutoffs=[115,190,415,600,1385,1800,3600,5400,7200],
          memory_mb={'25':3800,'50':3800,'100':6000,'200':13500},
          case_refs=refs,source=source['sources'],formal_batch=source['batch'],
          files={p.name:sha(p) for p in out.iterdir()},
          protocol='one pilot per scale, then first 20 common frozen cases per scale; one paired random initial decoding; solver clock 7200; preprocessing and replay separately charged; no external optimized starts')
write(out/'plan.json',plan)
print(sha(out/'plan.json'))
