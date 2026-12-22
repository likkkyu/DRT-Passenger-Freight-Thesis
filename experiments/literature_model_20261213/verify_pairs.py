"""Separate accounting check, pairwise uncertainty, no fitting of new policies."""
import pandas as pd,numpy as np
from pathlib import Path
g=Path(__file__).resolve().parent
d=pd.read_csv(g/'order_status.csv.gz')
assert not d.duplicated(['scene','rep','id']).any() and len(d)==18870
assert (d.groupby(['scene','id']).rep.nunique()==30).all()
assert set(d.B2)|set(d.B3)=={'Y','N','L'}
v=d[['B2','B3']].eq('Y')
a,b=v.B2,v.B3
assert (int((a&b).sum()),int((a&~b).sum()),int((b&~a).sum()))==(1212,421,397)
print('union, xor, xor fraction of union, xor fraction of total:',(a|b).sum(),(a^b).sum(),(a^b).sum()/(a|b).sum(),(a^b).mean())
t=d.assign(change=(a^b).astype(int),B2_only=(a&~b).astype(int),B3_only=(b&~a).astype(int)).groupby(['scene','id'])[['change','B2_only','B3_only']].sum()
print('distinct changed, in either direction, both directions:',(t.change>0).sum(),(t.B2_only>0).sum(),(t.B3_only>0).sum(),((t.B2_only>0)&(t.B3_only>0)).sum())
print('affected scenarios',t[t.change>0].index.get_level_values(0).nunique())
t.to_csv(g/'by_order.csv')
f=d.set_index(['scene','rep','id'])
cnt=lambda cols:f[cols].isin(['Y','L']).astype(int).groupby(level=[0,1]).sum()
m=f[['A2','A3','B2','B3']].eq('Y').astype(int).groupby(level=[0,1]).sum()
u=cnt(['B2','B3'])
assert m.shape==(960,4)
rng=np.random.default_rng(261212)
i=rng.integers(32,size=(10000,32,1));j=rng.integers(30,size=(10000,32,30))
for label,x in {'B3-B2 delivered':u.B3-u.B2,'B3-B2 timely':m.B3-m.B2,'A3-A2 timely':m.A3-m.A2,'diff in diff':m.B3-m.B2-m.A3+m.A2}.items():
 b=x.values.reshape(32,30)[i,j].mean((1,2))
 print(label,x.mean(),np.quantile(b,[.025,.975]),'scene signs (-/0/+)',np.sign(x.groupby(level=0).sum()).value_counts().sort_index().to_dict())
