from pathlib import Path
import zipfile,io,hashlib,sys,json,csv
import numpy as np
f=Path(__file__).resolve().parent
root=f.parents[1];d=root/'deliverables/学位论文_20261209';src=f.parent/'ch4_factorial_20261211'
e=f.parent/'dynamic_calibrated_20261212'
digest=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
with zipfile.ZipFile(next(d.glob('六组动态调度*zip'))) as z:
 original=z.read('experiments/dynamic_calibrated_20261212/input_files.sha256').decode()
 assert original==(e/'input_files.sha256').read_text()
 assert z.read('experiments/dynamic_calibrated_20261212/runs.csv')==(e/'runs.csv').read_bytes()
mismatch=[]
for l in original.splitlines():
 previous,path=l.split(None,1);actual=digest(root/path)
 if actual!=previous:
  print('DIFFERENT',path,'before',previous,'now',actual)
  mismatch.append(path)
assert mismatch==['experiments/ch4_factorial_20261211/runs.json']
print('10 of 11 hashes match; archived dynamic CSV identical')
with zipfile.ZipFile(next(d.glob('静动态模型审计*zip'))) as z:
 a=z.read('experiments/model_audit_20261212/factorial10.csv')
 assert a==(f.parent/'model_audit_20261212/factorial10.csv').read_bytes()
 old={(int(x['scene']),int(x['add']),int(x['reorder'])):x for x in csv.DictReader(io.StringIO(a.decode())) if x['rep']=='0'}
rows=json.loads((src/'runs.json').read_bytes())
assert len(rows)==len(old)==128
energy=f.parent/'drt_energy_20261202';sys.path.insert(0,str(energy))
from run import DEFAULT_POOL,read,digest as digest_pool,torch,RoadRouteEngine,service
protocol=read(energy/'formal/protocol.json');assert digest_pool(DEFAULT_POOL)==protocol['pool']
pool=torch.load(DEFAULT_POOL,weights_only=True)['data'];torch.set_num_threads(1)
for ix,x in enumerate(rows):
 i=x['scene'];o=old[i,x['add'],x['reorder']]
 assert (i,x['add'],x['reorder'])==(protocol['indices'][ix//4],ix%4//2,ix%2)
 assert x['routes']==json.loads(o['routes'])
 assert x['old'][0]==int(o['old']) and x['new'][0]==int(o['new'])
 assert abs(x['old'][1]+x['new'][1]-float(o['km']))<1e-6
 assert abs(np.mean(x['delta'],axis=0)[0]-float(o['pwait']))<1e-8
 b=read(energy/f'formal/scene_{i:03}.json')['pax'];k=b['keep']
 assert x['ref']==[[k[(n-1)%len(k)]+1+50*(n>len(k)) for n in r] for r in b['routes']]
 assert x['cargo']==[j+1 for j in range(50) if pool[i]['node_type'][j]!=1]
 en=RoadRouteEngine(pool[i],protocol['config'],protocol['profile'],vehicles=9)
 p,q=[service(en,r,list(range(50))) for r in (x['ref'],json.loads(o['routes']))]
 assert sorted(p)==sorted(q)==x['pax']
 assert np.array_equal(np.maximum(0,[[q[j][a]-p[j][a] for a in (0,1)] for j in sorted(p)]),x['delta'])
print('128 routes, cargo, original schedule, distances, passenger deltas verified against archived rep=0, formal data and road pool')
with (f.parent/'sz_replan_20261212/input.txt').open() as h:
 for x in rows[::4]:
  n,m=map(int,h.readline().split());assert x['scene']==n and len(x['ref'])==m
  for route in x['ref']:assert list(map(int,h.readline().split()))==[len(route),*route]
  for _ in range(404):assert h.readline()
 assert not h.read().strip()
print('32 scene IDs and 171 passenger trips verified against earlier planning input.txt')
# Recompute the legacy summary in memory without the writer.
oldsum=read(src/'summary.json');ns={'__file__':str(src/'summarize.py')}
code=(src/'summarize.py').read_text().split("(here/'summary.json').write_text")[0]
assert "write_text" not in code and 'open(' not in code
exec(code,ns)
s=json.loads(json.dumps(ns['out']))
for k in oldsum:
 if k not in ('elapsed','means'):assert s[k]==oldsum[k],k
assert np.array_equal(np.array(oldsum['means'])[:,:12],np.array(s['means'])[:,:12])
for q in [oldsum,s]:print('seconds: means',np.array(q['means'])[:,-1],'range',q['elapsed'])
print('All legacy non-timing summary entries identical. Historical per-run seconds unavailable.')
