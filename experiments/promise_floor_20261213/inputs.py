from pathlib import Path
import hashlib,json,csv
g=Path(__file__).resolve().parent;root=g.parents[1];e=g.parent/'dynamic_calibrated_20261212'
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
a=[]
for m in ['SHA256SUMS','input_files.sha256']:
 for s in (e/m).read_text().splitlines():
  h,n=s.split('  ',1)
  if n.startswith('deliverables/') or not n.endswith(('.py','.json.gz','.csv','.cpp','.pt','.json')) or '/before/' in n:continue
  f=root/n;r=sha(f)
  if r!=h:
   print('mismatch:',n,h,r)
   assert n=='experiments/ch4_factorial_20261211/runs.json'
  a.append([n,h,r])
print('checked',len(a),'files')
with (g/'input_check.csv').open('w') as fp:
 w=csv.writer(fp);w.writerow(['file','original sha256','actual sha256']);w.writerows(a)
sel=[{k:v[k] for k in ['scene','ref','cargo']} for v in json.loads((g.parent/'ch4_factorial_20261211/runs.json').read_text())[::4]]
assert len(sel)==32
(g/'scene_inputs.json').write_text(json.dumps(sel,sort_keys=True))
print('scene_inputs.json',sha(g/'scene_inputs.json'))
print('independent and regular raw counts',len(list((e/'raw').glob('*.gz'))))
old=g.parent/'ch6_budget_20261213'
assert sha(g/'scene_inputs.json')==sha(old/'scene_inputs.json')
paths=[g.parent/'ch4_factorial_20261211/runs.json',g.parent/'sz_replan_20261212/plans.json',e/'runs.csv',e/'search.dylib',old/'runs.csv.gz',e/'accel.py',e/'simulate.py',e/'search.cpp',e/'verify.py']
(g/'drivers.sha256').write_text(''.join(sha(f)+'  '+str(f.relative_to(root))+'\n' for f in paths))
