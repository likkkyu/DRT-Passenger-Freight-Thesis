from pathlib import Path
import hashlib, json, gzip, torch, shutil
root=Path('experiments');folder=Path(__file__).resolve().parent
l=root/'shenzhen_real_road_20261112'
b=root/'drt_energy_20261202/formal'
sources={}
def sign(path):
 sources[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
 return sources[str(path)]
def read(path):
 sign(path)
 return json.loads(path.read_bytes())
p=read(b/'protocol.json')
f=l/'road_native_formal_test_v1_seed2026111401_n128.pt'
assert sign(f)==p['pool']
data=torch.load(f,map_location='cpu',weights_only=True)['data']
j=read(root/'thesis_review_20261213/joint.json')
assert len(j)==384
scenes=[]
for i in p['indices']:
 x=data[i]; old=read(b/f'scene_{i:03}.json')['pax']
 ids=old['keep'];ref=[[ids[(v-1)%len(ids)]+1+50*(v>len(ids)) for v in r] for r in old['routes']]
 s={k:x[k].tolist() for k in ['road_travel_time_matrix_hours','road_distance_matrix_km','node_type','demand_passenger','demand_cargo','time_windows']}
 s['loc']=[None]*100
 orders=sorted([j+1 for j,k in enumerate(s['node_type'][:50]) if k!=1],key=lambda v:(s['time_windows'][v-1][1],v))
 orig={}
 for r in j:
  if r['scene']==i:
   assert ref==r['passenger_routes'] and orders==r['orders']
   orig[str(r['b'])+'_'+str(r['h'])]={k:r[k] for k in ['routes','cargo','km','delay','p90','counts']}
 assert len(orig)==12
 scenes.append(dict(i=i,s=s,ref=ref,orders=orders,orig=orig))
sign(l/'road_route_engine.py')
shutil.copyfile(l/'road_route_engine.py',folder/'road_route_engine.py')
(folder/'source.json').write_text(json.dumps(sources,indent=2))
(folder/'cases.gz').write_bytes(gzip.compress(json.dumps(dict(cfg=p['config'],scenes=scenes),separators=(',',':')).encode(),mtime=0))
print('exported',len(scenes))
