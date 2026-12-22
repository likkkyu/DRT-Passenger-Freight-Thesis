import runpy,pathlib
globals().update(runpy.run_path(str(pathlib.Path(__file__).with_name("run.py"))))
# First B1 pair by file, original trip and order. Require a single intervening hold
# with no other clock change over that part of the passenger's ride.
for path in sorted((N/'raw').glob('*.json.gz')):
 with gzip.open(path) as f:rows=json.load(f)
 group={x[0]['lead']:x for x in rows if x[0]['arm']=='B1'}
 a=group[-1];b=group[0]
 if not any(x[-1]!=y[-1] and y[-1] for x,y in zip(a[1],b[1])):continue
 i,j=a[0]['scene'],a[0]['rep'];_,h,_,w,p,_,_,target,dep,ref=inputs(i,'B')
 old,new=[trial(i,j,'B1',0,L) for L in (-1,0)]
 assert record(old,-1)[0]['run_hash']==a[0]['run_hash'] and record(new,0)[0]['run_hash']==b[0]['run_hash']
 s,t=[{z['node']:z for z in x['log'] if z['event']=='service'} for x in (old,new)]
 for k,r in enumerate(ref):
  for v in sorted(u for u in r if u<=50):
   prev=s[v+50]['start']-s[v]['finish'];after=t[v+50]['start']-t[v]['finish']
   limit=min(70,h[v,v+50]+30)
   if prev>limit+.006 or after<=limit+.006 or abs(t[v]['finish']-s[v]['finish'])>1e-7:continue
   seq=r[r.index(v):r.index(v+50)+1]
   hold=[x for x in seq if x<=50 and t[x]['start']-max(t[x]['arrival'],w[x,0])>.006]
   if len(hold)!=1: continue
   u=hold[0]
   if abs(t[u]['arrival']-s[u]['arrival'])>1e-7 or abs(t[u]['arrival']-s[u]['start'])>1e-7:continue
   if abs(t[u]['start']-s[u]['start']-(after-prev))>1e-6: continue
   print('case rep vehicle order waitFor',i,j,k,v,u,'limit',limit,'ride minutes',prev,after)
   print('node,target,original arrival,old start,old finish,new arrival,new start,new finish')
   for x in seq:print(x,target.get(x),*[z[x][q] for z in [s,t] for q in ['arrival','start','finish']])
   with gzip.open(N/'witness.json.gz','wt') as f:json.dump([old,new],f)
   sys.exit(0)
raise AssertionError('no example')
