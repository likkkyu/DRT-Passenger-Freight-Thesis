"""Freeze model pilot from the paused, independent timing experiment."""
from pathlib import Path
import sys
import shutil
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'wtc_shared_decoder_20261221'))
from experiment import ROOT,CAL,read,write,sha,verify_inputs,stamp

out=Path(sys.argv[1]).resolve()
out.mkdir(parents=True,exist_ok=False)
old=ROOT/'outputs/wtc_scip_time_20261221/paused_1102/plan.json'
plan=read(old)
assert all(sha(ROOT/k)==v for k,v in plan['source'].items())
assert plan['dev']==sha(CAL/'manifest.json')
for n in [25,50]:
    file=CAL/f'data_{n}.json'
    assert sha(file)==plan['files'][file.name]
    shutil.copyfile(file,out/file.name)
for name in ('strengthened.py','benchmark.py','launch.py'):
    shutil.copyfile(HERE/name,out/name)
plan.update(created=stamp(),parent_plan=sha(old),cases=[0],variants=['original','strengthened'],
            cutoffs={'25':[60,115],'50':[60,190]},scope='independent development case 0; paired native MILP versions; common initial route or no external route',
            files={p.name:sha(p) for p in out.iterdir()})
write(out/'plan.json',plan)
print(sha(out/'plan.json'))
