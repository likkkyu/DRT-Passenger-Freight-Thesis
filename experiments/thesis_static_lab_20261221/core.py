from data import *
from torch.utils.data import default_collate
from evaluate_model import build_model_from_checkpoint
from admission_lazy_v4 import clear
from route_engine import split_actions,RouteEngine
from run_v3 import install_policy
install_lazy_patches()
install_policy('learned')
from completion_guard import STATS
kw=dict(max_concurrent_open_orders=6,min_orders_per_dispatch=4,enable_delivery_viability=True,enable_viability_fallback=False,relax_pickup_commitment_trip_time=False)
old=ac.profile(50)
def setup(profile,alpha):
 Config.ALPHA_REJECT=alpha
 Config.set_normalization_profile(50,profile)
 return ac.parameters(Config)
def dataset(split):
 p=D/'data'/(split+'.pt')
 assert sha(p)==read(D/'data/manifest.json')[split]['sha']
 return torch.load(p,map_location='cpu',weights_only=True)
def source(seed):
 rec,=[x for x in read(E/'thesis_static_audit_20261221/verified.json')['models'] if x['args']['graph_size']==50 and x['args']['seed']==seed]
 p=E.parent/rec['path']
 assert sha(p)==rec['sha256']
 return torch.load(p,map_location='cpu',weights_only=False)
def model_for(seed,random=False):
 c=source(seed)
 torch.manual_seed(seed)
 m=build_model_from_checkpoint(c,torch.device('cpu'))
 if not random:m.load_state_dict(c['model_state_dict'])
 return m
def forward(m,rows,train=False):
 clear()
 for k in STATS:STATS[k]=0
 m.train(train)
 m.set_decode_type('sampling' if train else 'greedy')
 with torch.set_grad_enabled(train):
  j,ll,pi=m(default_collate(rows),return_pi=True,state_kwargs=kw)
 assert torch.isfinite(j).all() and torch.isfinite(ll).all() and not STATS['failed_recoveries']
 return j,ll,pi.tolist()
def verify(x,actions,c,p):
 v=ac.verify_actions(x,actions,50,c,p)
 routes=split_actions(actions,50)
 assert all(len(r)>=8 for r in routes) and len(routes)<=9
 ids=[i for r in routes for i in r if 1<=i<=50]
 pax=sum(int(x['node_type'][i-1]==1) for i in ids)
 assert len(ids)+actions.count(101)==50
 return dict(**v['cost'],pax=pax,cargo=len(ids)-pax,err=max(v['cost_errors'].values()),actions=actions)
