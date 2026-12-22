from pathlib import Path
import pandas as pd
import numpy as np
D=Path(__file__).resolve().parent
main=pd.read_csv(D/'runs.csv').query("cv==0.2 and reserve==0").assign(stream=0)
frames=[pd.read_csv(p) for p in sorted((D/'streams').glob('*.csv'))]
assert len(frames)==128
t=pd.concat([main]+frames,ignore_index=True)
assert len(t)==28800 and not t.duplicated(['stream','scene','rep','arm']).any()
t['base']=t.arm.str[0]
keys=['stream','scene','rep','base']
b=t[t.arm.str[1]=='1'].set_index(keys)
t=t.join(b[['overtime','km']],on=keys,rsuffix='_b',validate='many_to_one')
for k in ['overtime','km','paxok','own5','either']:
 assert t[t.arm.str[1]=='1'].groupby(['scene','rep','base'])[k].nunique().max()==1
t['full']=8*t.cargo-(t.km-t.km_b)-13.4*(t.overtime-t.overtime_b)
t['timely']=t.full-8*(t.cargo-t.both)
t.to_csv(D/'stream_runs.csv.gz',index=False)
s=t.groupby(['stream','arm'])[['cargo','both','full','timely','overtime','either']].mean()
s['overtime']*=3200/171;s['either']*=3200/958
s.to_csv(D/'stream_summary.csv')
print(s.round(4).to_string())
for g in ['A','B']:
 w=s.xs(g+'3',level=1)-s.xs(g+'2',level=1)
 print(g,'resequence - insertion',w.round(4).to_string())
