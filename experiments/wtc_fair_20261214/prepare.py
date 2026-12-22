from pathlib import Path
import json,sys,subprocess,io
N=Path(__file__).resolve().parent
E=N.parent
sys.path.insert(0,str(E/'sz_replan_20261212'))
from common import *
from run import subset_sample,make_start,solve,audit_routes
new=torch.load(N/'new.pt',map_location='cpu',weights_only=True)['data']
assert len(pool)==128 and len(new)==96
pool.extend(new)
assert len({tuple(z["road_node_ids"].tolist()) for z in pool})==224
def one(i):
 s=pool[i]; cfg=p['config']
 pax=[j for j in range(50) if s['node_type'][j]==1]
 sub=subset_sample(s,pax)
 engine=RoadRouteEngine(sub,cfg,p['profile'],vehicles=9)
 rs=solve(engine,make_start(engine),1234,.5,1000)['routes']
 assert audit_routes(sub,rs,cfg,vehicles=9)['valid']
 ref=[[pax[(n-1)%len(pax)]+1+50*(n>len(pax)) for n in r] for r in rs]
 assert len(ref)>1
 return dict(scene=i,cargo=[j+1 for j in range(50) if j not in pax],ref=ref)
def main():
 from multiprocessing import Pool
 todo=list(range(128,224))
 assert len(todo)==96
 dest=N/'passenger'
 dest.mkdir(exist_ok=True)
 with Pool(3) as pool:
  for z in pool.imap(one,[i for i in todo if not (dest/f'{i}.json').exists()]):
   (dest/f"{z['scene']}.json").write_text(json.dumps(z))
   print(z['scene'],end=' ',flush=True)
 data=[read(dest/f'{i}.json') for i in todo]
 src=E/'sz_replan_20261212'
 exe=str(N/'plan')
 subprocess.run(['clang++','-std=c++17','-O3',str(src/'plan.cpp'),'-o',exe],check=True)
 result=[]
 old={i:rs for (i,rs) in [(r['scene'],r['ref']) for r in read(src/'plans.json') if r['arm']=='buffer']}
 for x in data:
  i=x['scene'];f=io.StringIO()
  print(i,len(x['ref']),file=f)
  for r in x['ref']:print(len(r),*r,file=f)
  for a in setup(x):np.savetxt(f,a,fmt='%.15g')
  t=subprocess.check_output([exe,'24000','2'],input=f.getvalue(),text=True).split()
  assert int(t[0])==i
  seq=list(map(int,t[3:]));rs=[]
  while seq:
   n=seq.pop(0);rs.append(seq[:n]);seq=seq[n:]
  assert len(rs)==len(x['ref']) and sorted(sum(rs,[]))==sorted(sum(x['ref'],[])) and min(map(len,rs))>=8
  if i in old:assert old[i]==rs,i
  result.append(dict(**x,buffer=rs,bad=float(t[1]),group='fresh'))
 print('nonzero',[(x['scene'],x['bad']) for x in result if x['bad']>0])
 assert not (N/'fixed.json').exists()
 (N/'fixed.json').write_text(json.dumps(result))
if __name__=='__main__':main()
