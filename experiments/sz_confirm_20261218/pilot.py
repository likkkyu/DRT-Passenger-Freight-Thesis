from inspect_bridge import *
def prep(s):
 keep=[j for j in range(50) if s['node_type'][j]==1]
 sub=subset_sample(s,keep);n=len(keep)
 ix=[0]+[j+1 for j in keep]+[j+51 for j in keep]
 mask=s['pd_pair_mask'][ix][:,ix]
 assert mask.sum()==2*n and torch.equal(mask,mask.T) and torch.equal(mask,sub['pd_pair_mask']|sub['pd_pair_mask'].T)
 sub['pd_pair_mask']=mask.clone()
 assert sub['node_type'].sum()==2*n and not sub['demand_cargo'].any()
 Config.DEFAULT_NUM_VEHICLE_RATIO=8.5/n
 assert Config.HARD_VEHICLE_LIMIT and math.ceil(n*Config.DEFAULT_NUM_VEHICLE_RATIO)==9
 Config.set_normalization_profile(n,c.p['profile'])
 return sub,n,keep
def nn(sub,n,m):
 batch=default_collate([{k:sub[k] for k in MODEL_KEYS}])
 with torch.no_grad():
  costs,ll,pi=m(batch,return_pi=True,state_kwargs=STATE_KWARGS)
 assert torch.isfinite(costs).all() and torch.isfinite(ll).all()
 clean,forced=MCVRPPDTW._sanitize_underfilled_dispatches(pi,n,4)
 return split_actions(clean[0].tolist(),n),int(forced[0]),pi[0].tolist()
if __name__=='__main__':
 M=models()
 for i in c.p['indices'][:3]:
  sub,n,keep=prep(c.pool[i])
  for key,m in M.items():
   t=time.monotonic()
   routes,f,seq=nn(sub,n,m)
   au=audit_routes(sub,routes,c.p['config'],vehicles=9)
   print(i,n,key,f,len(routes),au['completed'],au['valid'],round(time.monotonic()-t,3),au['violations'][:2],flush=True)
