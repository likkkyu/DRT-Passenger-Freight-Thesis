"""Separate-process reproducibility test using original neural module sequence, no simulator imports."""
from pathlib import Path
import json,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'sz_confirm_20261218'))
import stage1 as a
a.init()
assert Path(sys.modules['state_mcvrptw_v2'].__file__).resolve()==D.parents[1]/'state_mcvrptw_v2.py'
s=a.torch.load(D/'sample.pt',map_location='cpu',weights_only=True)['data']
# First, middle and last of the new sample. Execute after plans exist.
for i in [352,400,447]:
 plans=json.loads((D/f'plans/{i}.json').read_text())
 sub,n,keep=a.prep(s[i-352])
 for k in ['1234','4321','8765','I']:
  if k=='I':
   eng=a.c.RoadRouteEngine(sub,a.c.p['config'],a.c.p['profile'],vehicles=9)
   raw=a.make_start(eng)
  else:
   raw,f,q=a.nn(sub,n,a.M[k])
   assert q==plans[k]['seq'] and f==plans[k]['forced']
  assert [[keep[(v-1)%n]+1+50*(v>n) for v in r] for r in raw]==plans[k]['raw']
  print(i,k,'original import order matched')
