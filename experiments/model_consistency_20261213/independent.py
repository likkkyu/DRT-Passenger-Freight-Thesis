from pathlib import Path
import torch,subprocess,tempfile,json,hashlib
from decimal import Decimal
import numpy as np
h=Path(__file__).resolve().parent;e=h.parent
inp=e/'shenzhen_real_road_20261112/road_native_formal_test_v1_seed2026111401_n128.pt'
pool=torch.load(inp,weights_only=True,map_location='cpu')['data']
folder=e/'drt_energy_20261202/formal'
with tempfile.TemporaryDirectory() as td:
 t=Path(td)
 with (t/'input').open('w') as out:
  for i in sorted(json.loads((folder/'protocol.json').read_text())['indices']):
   z=pool[i];tm=z['road_travel_time_matrix_hours'].double().numpy()*60
   p=json.loads((folder/f'scene_{i:03}.json').read_text())['pax'];ids=p['keep']
   print(i,len(p['routes']),file=out)
   for v in range(101):
    w=z['time_windows'][v-1].double().numpy()*60-600 if v else [0,360]
    a=round(float(z['demand_passenger'][v-1])*15) if v else 0
    b=round(float(z['demand_cargo'][v-1])*20) if v else 0
    print(*w,a,b,*tm[v],file=out)
   for q in p['routes']:
    print(len(q),*[ids[(v-1)%len(ids)]+1+50*(v>len(ids)) for v in q],file=out)
 subprocess.run(['clang++','-std=c++17','-O3',str(h/'traverse.cpp'),'-o',str(t/'traverse')],check=True)
 with (t/'input').open() as fin,(h/'independent.txt').open('w') as out:
  subprocess.run([str(t/'traverse')],stdin=fin,stdout=out,check=True)
