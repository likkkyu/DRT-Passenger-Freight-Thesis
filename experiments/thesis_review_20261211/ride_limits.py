from pathlib import Path
import sys,json,numpy as np
E=Path('experiments').resolve()
sys.path.insert(0,str(E/'drt_energy_20261202'))
from run import DEFAULT_POOL,read,digest,torch,RoadRouteEngine,service
p=read(E/'drt_energy_20261202/formal/protocol.json');pool=torch.load(DEFAULT_POOL,weights_only=True)['data']
for pos in (0,2):
 dif=[]
 for x in read(E/'ch4_20261210/results.json')[pos::12]:
  e=RoadRouteEngine(pool[x['scene']],p['config'],p['profile'],9);a,b=[service(e,r,list(range(50))) for r in (x['passenger_routes'],x['routes'])]
  dif.extend([b[i][0]-a[i][0] for i in a])
 print('early',pos,len(dif),min(dif),sum(x<-.006 for x in dif),sum(x< -5.006 for x in dif))
sys.path.insert(0,str(E.parent/'thesis_research_20261107'))
from threshold_model import ThresholdEngine
from paired_fleet_study import C, PROFILE
from verify_paired_fleet import fingerprints
src=E.parent/'thesis_research_20261107/dynamic_stochastic_epoch_formal_20261128'
s,_=fingerprints(src/'cases.pt')
print(s[0].keys())
for key in ('D1-SP','D2-SP'):
 rides=[];dyn=[];joint=[];excess=[]
 for i,sample in enumerate(s):
  eng=ThresholdEngine(sample,C,PROFILE,4,vehicles=9)
  scene=read(src/f'scenario_{i:03}.json')
  for r in scene['rows']:
   if r['label']!=key:continue
   sv={e['node']:e for e in r['log'] if e['event']=='service'}
   for n,v in sv.items():
    if n>50:continue
    drop=sv[n+50];pax=int(sample['node_type'][n-1]);ride=drop['start']-v['finish']
    direct=eng.distance[n][n+50]*60/eng.c['VEHICLE_SPEED']
    fail=pax and ride>min(70,direct+30)+.006
    if pax:rides.append(fail);excess.append(ride-direct-30)
    if not pax and scene['releases'][str(n)]>0:dyn.append(1)
    joint.append(not fail and v['start']<=(float(sample['time_windows'][n-1,1])-10)*60+.006 and drop['arrival']<=(float(sample['time_windows'][n+49,1])-10)*60+.006)
 print(key,len(rides),sum(rides),len(dyn),sum(joint),np.mean(joint),max(excess))
