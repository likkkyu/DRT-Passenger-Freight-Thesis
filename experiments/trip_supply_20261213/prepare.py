from pathlib import Path
import sys,hashlib,gzip,json
g=Path(__file__).resolve().parent;n=g.parent/'promise_floor_20261213'
sys.path.insert(0,str(n))
from crosscheck import inputs,road,src
files=[road,src/'plans.json',g.parent/'sz_time_20261212/affine.json',n/'runs.csv.gz',n/'crosscheck.py',n/'scene_inputs.json']+[g.parent/'dynamic_calibrated_20261212'/name for name in ('simulate.py','accel.py','search.cpp','search.dylib')]+[g.parents[1]/'thesis_research_20261107'/name for name in ('dynamic_events.py','dynamic_travel.py','dynamic_suffix.py','stochastic_travel.py','dynamic_pilot.py')]
(g/'inputs.sha256').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(g.parents[1]))+'\n' for p in files))
data=[]
for z in json.loads((n/'scene_inputs.json').read_text()):
 i=z['scene'];d,h,m,w,p,f,rel,tar,dep,ref=inputs(i,'B')
 ids=[0]+sorted(v for r in ref for v in r)
 small=lambda a:{u:{v:float(a[u,v]) for v in ids} for u in ids}
 data.append(dict(i=i,d=small(d),m=small(m),p={v:round(p[v]) for v in ids},hi={v:w[v,1] for v in ids},lo={v:w[v,0] for v in ids},bound={v:min(70,h[v,v+50]+30) for v in tar},tar=tar,dep=dep,ref=ref))
assert sum(len(z['tar']) for z in data)==958
with gzip.open(g/'schedule.json.gz','wt') as out:json.dump(data,out,separators=(',',':'))
