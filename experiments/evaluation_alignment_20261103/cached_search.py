"""Run-local exact memoization; never share cached evaluations across instances."""
import copy
from cpu_search_pilot import PilotSA,PilotGA

class CacheMixin:
 def __init__(self,*a,**kw):
  super().__init__(*a,**kw);self.memo={};self.cache_hits=0;self.cache_misses=0
 def bind_sample(self,sample):
  if not hasattr(self,'cache_sample'):self.cache_sample=sample
  if self.cache_sample is not sample:raise ValueError('A cached solver must not be reused across samples')
 def cached_call(self,key,call,proposal):
  callback=self.recorder
  if key in self.memo:
   self.cache_hits+=1;value=copy.deepcopy(self.memo[key])
  else:
   self.cache_misses+=1;self.recorder=lambda *a:None
   try:value=call()
   finally:self.recorder=callback
   self.memo[key]=copy.deepcopy(value)
  callback(value[0],value[1],proposal)
  return value

class CachedSA(CacheMixin,PilotSA):
 def evaluate_cost(self,sample,routes):
  self.bind_sample(sample)
  return self.cached_call(tuple(tuple(r) for r in routes),lambda:super(CachedSA,self).evaluate_cost(sample,routes),routes)

class CachedGA(CacheMixin,PilotGA):
 def evaluate_chromosome(self,sample,chromosome):
  self.bind_sample(sample)
  return self.cached_call(tuple(chromosome),lambda:super(CachedGA,self).evaluate_chromosome(sample,chromosome),chromosome)
