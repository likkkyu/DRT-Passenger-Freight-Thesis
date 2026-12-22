from pathlib import Path
import sys,math,pandas as pd,numpy as np,json,hashlib
from multiprocessing import Pool
g=Path(__file__).resolve().parent;sys.path.insert(0,str(g.parent/'dynamic_calibrated_20261212'))
import simulate as sim,verify as audit
from audit_dynamic import normal
from stochastic_travel import LognormalTravelField,TravelDraw
alternate='recent' in sys.argv
profiles=pd.read_csv(g/'profile.csv').query('coverage==0.9').sort_values(['day','slot'])
if alternate:profiles=pd.read_csv(g/'window.csv').query('first==11 and day>=22').sort_values(['day','slot'])
grid=profiles.factor.to_numpy().reshape(10,48);by_slot={(int(x.day),int(x.slot)):x.factor for x in profiles.itertuples()}
class Historical(LognormalTravelField):
 def draw(self,nominal,departure,source,target,vehicle,trip,traversal_index):
  slot=int(departure//15);block=int(departure//30)
  specific=self._normal('leg',block,int(source),int(target),int(vehicle),int(trip),int(traversal_index))
  var=math.log1p(.2**2)/2
  m=math.exp(math.sqrt(var)*specific-var/2)
  if self.coefficient_of_variation==.2:m*=grid[self.replication//3,slot]
  return TravelDraw(nominal,nominal*m,m,slot,0.,specific)
def check(seed,j,c,t,u,v,k,f,z):
 # independent event-log reconstruction using original key method
 v0=math.log(1.04)/2
 r=normal((seed,j,'leg',math.floor(t/30),u,v,k,f,z))
 m=by_slot[22+j//3,math.floor(t/15)] if c>0 else 1.
 return m*math.exp(r*math.sqrt(v0)-.5*v0)
# Positive flag adds the external common multiplier; both conditions retain the same idiosyncratic component.
sim.LognormalTravelField=Historical;audit.timefactor=check
arms=[('A1',0),('A2',0),('A3',0),('B1',0),('B2',0),('B3',0),('B2',10),('B3',10),('B2',20),('B3',20)]
def work(args):
 i,j=args;result=[]
 for mode in (['recent'] if alternate else ['paired','external']):
  for a,r in arms:
   run=sim.simulate(i,j,a,cv=.2 if mode!='paired' else .01,reserve=r,fast=True)
   run['cv']=int(mode!='paired')
   data=json.dumps(run,separators=(',',':'))
   row,ride=audit.verify(json.loads(data))
   assert len(ride)==row['pax']
   row.pop('cv')
   row.update(mode=mode,day=22+j//3,trial=j%3,log_sha256=hashlib.sha256(data.encode()).hexdigest())
   result.append(row)
 return result
if __name__=='__main__':
 folder=g/('recent_runs' if alternate else 'audit_runs');folder.mkdir(exist_ok=True)
 jobs=[(x['scene'],j) for x in sim.scenes for j in range(30) if not (folder/f"{x['scene']}_{j}.csv").exists()]
 with Pool(4) as workers:
  for n,rows in enumerate(workers.imap_unordered(work,jobs)):
   i=rows[0]['scene'];j=rows[0]['rep'];dest=folder/f'{i}_{j}.csv'
   pd.DataFrame(rows).to_csv(dest.with_suffix('.tmp'),index=False);dest.with_suffix('.tmp').replace(dest)
   if n%20==0 or n==len(jobs)-1:print(n+1,len(jobs),flush=True)
