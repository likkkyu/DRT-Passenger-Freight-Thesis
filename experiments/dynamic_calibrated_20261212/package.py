from pathlib import Path
from hashlib import sha256
import zipfile,difflib
d=Path(__file__).resolve().parent
r=d.parents[1];src=r/'thesis_research_20261107';exp=d.parent
dest=r/'deliverables/学位论文_20261209'
files=[src/'dynamic_travel.py'];diff=[]
for b in sorted((d/'before').glob('*.py')):
    f=exp/'ch6_joint_20261211'/b.name if b.name=='reserve_filter.py' else src/b.name
    files.append(f)
for f in files:
    b=d/'before'/f.name
    diff.extend(difflib.unified_diff(b.read_text().splitlines(True) if b.exists() else [],f.read_text().splitlines(True),'a/'+str(f.relative_to(r)) if b.exists() else '/dev/null','b/'+str(f.relative_to(r))))
(d/'interface.diff').write_text(''.join(diff))
def h(f):return sha256(f.read_bytes()).hexdigest()
inputs=[exp/'sz_time_20261212/affine.json',exp/'sz_replan_20261212/plans.json',exp/'sz_replan_20261212/runs.csv.gz',exp/'sz_replan_20261212/common.py',exp/'drt_energy_20261202/formal/protocol.json',exp/'ch4_factorial_20261211/runs.json',exp/'shenzhen_real_road_20261112/road_native_formal_test_v1_seed2026111401_n128.pt',src/'dynamic_pilot.py',src/'stochastic_travel.py',*dest.glob('*六组动态调度对照实验稿*.*')]
assert len(inputs)==11
(d/'input_files.sha256').write_text(''.join(f'{h(f)}  {f.relative_to(r)}\n' for f in inputs))
files+=sorted(f for f in d.rglob('*') if f.is_file() and f.suffix not in ('.dylib','.pyc') and not {'__pycache__','.DS_Store','SHA256SUMS'}&set(f.parts))
manifest=d/'SHA256SUMS'
manifest.write_text(''.join(f'{h(f)}  {f.relative_to(r)}\n' for f in files))
zfile=dest/'六组动态调度_代码与配对实验记录_20261212.zip'
with zipfile.ZipFile(zfile,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
 for f in files+[manifest]:z.write(f,str(f.relative_to(r)),compress_type=zipfile.ZIP_STORED if f.suffix=='.gz' else zipfile.ZIP_DEFLATED)
with zipfile.ZipFile(zfile) as z:
 assert z.testzip() is None
 for line in manifest.read_text().splitlines():
  hh,key=line.split('  ',1);assert sha256(z.read(key)).hexdigest()==hh
 print('checked',len(z.namelist()),zfile,zfile.stat().st_size)
