import sys,json,random,os,hashlib
from pathlib import Path
from multiprocessing import Pool
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'shenzhen_real_road_20261112'))
import prepare_road_native_pool as g
seed=2026121407
def init():
 global G,B
 g.torch.set_num_threads(1)
 G=g.load_overpass(g.GRAPH); B=json.loads((g.HERE/'protocol.json').read_text())['bbox_wgs84']
 assert g.digest(g.GRAPH)=='572f667e850d1c352768315e37da09d9f20f8a2bc7cff3f7e24187e16cf4331f'
def job(inp):
 j,s=inp
 rng=random.Random(seed*1000003+j)
 nodes,ll,norm,dist,t,info,n=g.graph_terminals(G,B,s,rng)
 s.update(depot=norm[0],loc=norm[1:],time_windows=g.recompute_time_windows(s,dist,rng).tolist(),road_node_ids=nodes,road_lonlat=ll,road_distance_matrix_km=dist.tolist(),road_travel_time_matrix_hours=t.tolist())
 assert len(set(nodes))==101
 return g.to_tensor(s)
if __name__=='__main__':
 assert not (D/'new.pt').exists()
 a=g.make(n=50,samples=96,seed=seed,ratio=None,tw=1.,excess=1.)['data']
 b=[]
 with Pool(4,initializer=init) as pool:
  for q in pool.imap(job,enumerate(map(g.to_python,a))):
   b.append(q)
   if len(b)%8==0:print('generated',len(b),flush=True)
 assert len(b)==96
 g.torch.save({'seed':seed,'data':b,'graph':g.digest(g.GRAPH)},D/'new.pt')
