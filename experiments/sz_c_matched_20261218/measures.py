import pandas as pd, numpy as np
p=pd.read_csv('plan_audit.csv')
s=p[p.group=='I'];print('orders',s.n.sum(),4800-s.n.sum(),s.K.mean())
print('plans',p.groupby('group').agg({'ok':'sum','initial':'mean','rawK':'mean','placed':'mean','same_arcs':'sum','raw_arcs':'sum','from_projected':'mean','shift_I':'mean','identical_I':'sum'}).round(4).to_string())
print(p[p.ok==0][['key','scene','violation']])
t=pd.read_csv('summary.csv',dtype={'group':str});q=t[(t.scope=='common7')&t.group.isin(['D','I','R'])]
print(q[['group','policy','n','both','accepted','shared','passrate','loss100','km','extra_km','money','money10','pickup_ride_rate','return_ot','freightrate']].round(4).to_string(index=False))
c=pd.read_csv('contrasts.csv')
print(c.query("(scope=='common7' and ((contrast=='D-I' and policy=='J2') or (contrast=='D' and policy=='J2-T10' and metric in ['passrate','both','loss100']) or (policy=='J2' and metric=='both') or (policy=='B' and metric=='passrate' and contrast=='D-I') or (policy=='interaction' and metric in ['both','loss100']))) or (scope!='common7' and policy=='J2' and contrast=='D-I' and metric in ['passrate','both'])").round(5).to_string(index=False))
