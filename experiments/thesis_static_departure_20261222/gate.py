"""Counterfactual at a clean depot. Do not infer the policy could generate the prior trips."""
from run import *
import tempfile,torch
from unittest.mock import patch
sys.path.insert(0,str(P.parent/'drl_canonical_audit_20261115'))
import audit_common as ac
from evaluate_lazy_v4_canonical import install_lazy_patches
import clock_patch,admission_lazy_v4 as lazy
with tempfile.TemporaryDirectory()as tmp:
    with patch.object(clock_patch,'P',Path(tmp)),patch.object(lazy,'__file__',str(Path(tmp)/'admission_lazy_v4.py')):
        install_lazy_patches()
assert lazy.reference.MAX_SEARCH_NODES==2000
out,inp,res=map(Path,sys.argv[1:]);out.mkdir()
def tag(z):return tuple(int(z[k])for k in ('n','e','i','draw'))
with (res/'cases.csv').open(encoding='utf-8-sig')as f:cases={tag(z):z for z in csv.DictReader(f)}
rows=[]
def trial(st,seq):
    for i,v in enumerate(seq):
        try:mask=st.get_mask()
        except RuntimeError as exc:
            if 'No base action' not in str(exc):raise
            return i,'empty'
        if mask[0,0,v]:return i,'base'
        if not st._hard4_certify_one(0,v,mask):return i,'certificate'
        st=st.update(torch.tensor([v]),current_mask=mask)
    return len(seq),'pass'
for n in (100,200):
    xs=load(inp/f'x{n}.json')
    for z in load(inp/f'a{n}.json'):
        if tag(z)not in cases:continue
        lazy.clear()
        ac.Config.set_normalization_profile(n,z['p'])
        s=xs[z['i']];trips,_=parse(z)
        batch={k:torch.tensor([s[k]],dtype=torch.float32)for k in s}
        root=ac.MCVRPPDTW.make_state(batch,allow_reject=True,deadlock_limit=2,max_concurrent_open_orders=6,min_orders_per_dispatch=4,
            enable_delivery_viability=True,enable_viability_fallback=False,relax_pickup_commitment_trip_time=False)
        for t in trips[:-1]:
            for a in t:
                root.visited_[0,0,a]=1
                if a<=n:root.picked_up_[0,0,a-1]=1
        root.used_vehicles.fill_(len(trips)-1)
        assert not root.has_open_started_orders().any()
        u=cases[tag(z)];row={k:z[k]for k in ('n','e','i','draw')}
        row.update(k=int(u['any_k']),original_len=len(trips[-1]),prior=u['prior'])
        row['stopped'],row['why']=trial(root,trips[-1])
        for name in ('any','pax','all'):
            route=json.loads(u[name+'_route'])
            m,status=trial(root,route+[0]) if route else (None,'missing')
            row[name+'_stop']=m;row[name+'_why']=status
        rows.append(row)
        if not len(rows)%20:print(len(rows),flush=True)
table(out,'gates',rows)
