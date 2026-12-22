"""First lexicographic case with a single alternate on-time delivery and no original delivery; B2 also serves one."""
import sequence as diag
from experiment import *
import accel,wide_accel,simulate as source
fs=sorted((V/'order').glob('*.json.gz'))
for f in fs:
 u=json.load(gzip.open(f))[0];v=json.load(gzip.open(V/'raw'/f.name))[13];z=json.load(gzip.open(V/'raw'/f.name))[9]
 if v[0]['cargo']==0 and u[0]['both']==u[0]['cargo']==1 and z[0]['both']==1:break
assert f.name=='016_04.json.gz'
i,j=16,4
t,o,k=u[2][0][:3]
print('target',t,o,k)
for name,parent,fn,ref in [('original',source.Online,accel.accelerate,v),('wide',diag.Across,wide_accel.accelerate,u)]:
 trace=[]
 class Instrument(parent):
  def _decision_epoch(self,now):
   self.stamp=now;self.index=len(self.counts)
   super()._decision_epoch(now)
   if abs(now-t)<1.e-6:print(name,'round',self.index,'time',now,'used',self.used)
 def traced(sim):
  orig=fn(sim)
  def query(state,plan,order):
   start=sim.used
   response=orig(state,plan,order)
   if abs(sim.stamp-t)<1.e-6:
    trace.append([sim.index,order,state.vehicle_id,getattr(sim,'phase',3),start,sim.used,len(response)])
   return response
  return query
 source.Online=Instrument
 accel.accelerate=traced
 x=simulate(i,j,'B3',reserve=0,limit=500,fast=True)
 assert record(x)['run_hash']==ref[0]['run_hash']
 print(name,'order veh phase start end count',trace)
 print('order record',[ev for ev in x['log'] if ev.get('order')==o])
 print('trip_end',[ev for ev in x['log'] if ev.get('vehicle')==k and ev['event'] in ('trip_start','return')])
 print('service',[ev for ev in x['log'] if ev.get('node') in [o,o+50] and ev['event']=='service'])
