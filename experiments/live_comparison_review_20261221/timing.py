from pathlib import Path
import statistics as st,datetime as dt,json,csv,collections
D=Path(__file__).resolve().parent
folder=D.parents[1]/'outputs/wtc_shared_decoder_20261221/formal/raw/25'
rows=[];by=collections.defaultdict(list)
for f in sorted(folder.glob('*.json')):
 r=json.loads(f.read_text())
 start=dt.datetime.fromisoformat(r['started'])
 end=start+dt.timedelta(seconds=r['elapsed_s'])
 h=start.strftime('%H:%M:%S')
 ratio=r['cpu_s']/r['elapsed_s']
 group='before' if end.strftime('%H:%M')<'19:45' else 'training' if '20:08'<=h<'20:16' else 'review' if h<'21:15' else 'after'
 rec=dict(file=f.name,case=r['i'],method=r['method'],start=r['started'],cpu_ratio=ratio,evaluated=r['completed'],served=r['best']['audit']['total'],group=group,flag=ratio<.8 or group=='training')
 by[r['i']].append(rec);rows.append(rec)
with open(D/'mac_runs.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
for name in ('training','before','review'):
 for m in ('GA','SA'):
  r=[x for x in rows if x['group']==name and x['method']==m]
  print(name,m,len(r),round(st.mean(x['cpu_ratio'] for x in r),3),round(st.mean(x['evaluated'] for x in r),1))
flag=sorted(k for k,z in by.items() if any(x['flag'] for x in z))
print('training IDs',sorted(set(x['case'] for x in rows if x['group']=='training')))
print('screen IDs',len(flag),flag)
for name,accept in [('complete',lambda z:True),('no flag',lambda z:not any(x['flag'] for x in z)),('before',lambda z:all(x['group']=='before' for x in z))]:
 groups=[z for z in by.values() if len(z)==11 and accept(z)]
 print(name,len(groups),{m:round(st.mean(x['served'] for z in groups for x in z if x['method']==m)*4,3) for m in ['GA','SA','DRL']})
