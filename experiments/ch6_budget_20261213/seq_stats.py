"""Cross-check high-budget invariance and isolate candidate checking sequence."""
from analyze import *
raw=[]
for f in sorted((g/'order').glob('*.json.gz')):
 rows=json.load(gzip.open(f));assert len(rows)==6
 old=json.load(gzip.open(g/'raw'/f.name))
 assert old[15]==rows[3],f
 for d,counts,choices in rows:
  assert d['peak']==max(counts)<=d['limit'] and d['caps']==counts.count(d['limit'])
  assert len(choices)==d['accepted'] and d['arm']=='B3'
  raw.append(dict(d,budget=d['limit'],active=sum(v>0 for v in counts)))
v=pd.DataFrame(raw)
assert len(v)==5760 and not v.duplicated(k+['budget','reserve']).any()
print('High budget sequence identical in all 960 runs incl event hash')
res=[];old_n=len(ints)
for (buf,B),s in v.groupby(['reserve','budget']):
 s=s.set_index(k).sort_index();w=base['B1']
 assert s.index.equals(w.index)
 s['dkm']=s.km-w.km;s['deltaov']=s.overtime-w.overtime
 s['full']=8*s.cargo-s.dkm-13.4*s.deltaov;s['timely']=s.full-8*(s.cargo-s.both)
 s['share_active']=s.caps/s.active.replace(0,np.nan)*100;s['share_active']=s.share_active.fillna(0.)
 collect(('wide',buf,B),s)
 y=est['wide',buf,B]
 res.append(dict(reserve=buf,budget=B,**y.iloc[0].to_dict()))
 for tag,ref in [('vsB2',est['B2',buf,B]),('vsB3',est['B3',buf,B]),('vsB1',est['B1',0,0])]:
  interval(tag,'wide',buf,B,y-ref)
v.to_csv(g/'sequence.csv.gz',index=False,compression={'method':'gzip','mtime':1})
pd.DataFrame(res).to_csv(g/'sequence_levels.csv',index=False)
z=pd.DataFrame(ints[old_n:],columns=c.columns);z.to_csv(g/'sequence_ci.csv',index=False)
print(pd.DataFrame(res)[['reserve','budget','caps','tries','cargo','both','over','ok','full','timely']].round(4).to_string(index=False))
print(z.query("contrast in ['vsB2','vsB3'] and metric in ['both','cargo','ok','full'] and reserve==0 and budget<250000").round(4).to_string(index=False))
