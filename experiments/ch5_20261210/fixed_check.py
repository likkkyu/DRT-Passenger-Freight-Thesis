from pathlib import Path
import sys,json
p=Path(__file__).resolve().parent
src=p.parents[1]/'thesis_research_20261107'
sys.path.insert(0,str(src))
from paired_fleet_study import C
from verify_paired_fleet import fingerprints
s,_=fingerprints(src/'dynamic_equal_epoch_budget_20261127/cases.pt')
late=[[0,0] for j in range(3)];same=0;total=0
for i in range(32):
 a=json.loads((p/f'fixed{i}.json').read_text());init=[]
 total+=sum(v>0 for v in a['rel'].values())
 for j,k in enumerate(['D0','D1-SP','D2-SP']):
  log=a['results'][k]['log']
  init.append([e for e in log if e['time']==0 and e['event'] in ('accept','trip_start','leg_start')])
  for e in log:
   if e['event']=='service' and e['node']>50:
    m=e['node']-1
    if e['arrival']>(float(s[i]['time_windows'][m,1])-10)*60+.006:late[j][int(s[i]['node_type'][m])]+=1
 same+=init[0]==init[1]==init[2]
print(same,late,total)
