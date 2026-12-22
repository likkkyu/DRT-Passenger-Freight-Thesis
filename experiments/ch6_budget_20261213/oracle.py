"""Spot-check accelerated search against unaccelerated enumeration. Single CPU process."""
from experiment import *
from inspect import getsourcefile
import accel
print('accelerator',getsourcefile(accel))
assert Path(getsourcefile(accel)).resolve().parent==E
for i,j,a,r,b in [(6,0,'B3',0,500),(12,0,'B2',10,6000),(13,0,'B3',20,6000),(16,0,'B3',0,250000),(17,1,'A3',0,250000),(22,2,'B3',10,250000),(26,0,'B2',0,250000),(29,0,'A2',0,500)]:
 x=simulate(i,j,a,reserve=r,limit=b,fast=True)
 y=simulate(i,j,a,reserve=r,limit=b,fast=False)
 assert x==y,(i,j,a,r,b,[k for k in x if x[k]!=y[k]])
 print(i,j,a,r,b,sum(x['counts']),max(x['counts']),record(x)['run_hash'],flush=True)
