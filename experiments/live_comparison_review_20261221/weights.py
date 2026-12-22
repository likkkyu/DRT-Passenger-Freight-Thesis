import json,hashlib,torch
from pathlib import Path
torch.set_num_threads(1)
for n,p in json.load(open('experiments/wtc_four_20261221/frozen/index.json'))['config'].items():
 x=json.load(open(p));f=Path(x['model']['path'])
 assert hashlib.sha256(f.read_bytes()).hexdigest()==x['model']['sha256']
 ck=torch.load(f,weights_only=False,map_location='cpu')
 assert ck['normalization_profile']==x['profile']
 assert all(torch.isfinite(t).all() for t in ck['model_state_dict'].values())
 print(n,str(f),ck.get('epoch'),ck.get('selection_rule'),ck.get('business_clean'))
 a=ck['args']
 for k in ('seed','graph_size','alpha_reject','alpha_vehicle','alpha_energy','alpha_delay','alpha_unfulfilled','alpha_trip_overtime','cargo_delay_cost_30_60','cargo_delay_cost_60_plus','hard_cargo_pickup_timewindow','min_orders_per_dispatch','max_concurrent_open_orders','enable_delivery_viability','enable_viability_fallback','relax_pickup_commitment_trip_time','cost_semantics_version','hard4_admission_version','reject_warmup_epochs','reject_init_bias','pomo_size','epoch_size','lr','val_size','resume_path'):
  print(k,a.get(k,'?'),x['config'].get(k.upper(),x['kwargs'].get(k,'-')))
 print('profile',x['profile'])
 print({k:v for k,v in ck['results'].items() if k in ('service_rate','unfulfilled_rate','avg_unfulfilled_orders','business_clean')})
 print({k:v for k,v in ck['results'].items() if 'untouched' in k or 'started_not' in k or 'pickup_only' in k})
