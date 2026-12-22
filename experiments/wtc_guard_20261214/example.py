import gzip,json,glob
from experiment import configure,trial,audit
configure('check')
for f in sorted(glob.glob('check/*.json.gz')):
 for g in json.load(gzip.open(f)):
  d={x[0]['policy']:x for x in g};a,l,c,h=d['T10'];b,v,y,_=d['J']
  if not (a['loss']==1 and b['loss']==0 and len(c)==len(y)==a['both']==b['both']==1 and c[0][1:3]==y[0][1:3] and a['safe'] and b['safe'] and a['delays']):continue
  u=int(next(iter(l)))
  if not (u in c[0][4] and u in y[0][4] and abs(c[0][0]-y[0][0])<.000001):continue
  early=c[0][5][c[0][4].index(u)];late=y[0][5][y[0][4].index(u)]
  if early-late<1.5:continue
  z={}
  for k in ['P','T10','J']:
   x=trial(a['scene'],a['rep'],k)
   r,t=audit(x)
   assert x['choices']==d[k][2]
   z[k]=dict(row=r,case=t[u],choices=x['choices'],order=u)
  print(a['scene'],a['rep'],u,c[0][1],early,late,[z[k]['case'] for k in z])
  json.dump(z,open('example.json','w'),default=lambda x:x.item());quit()
print('no illustrative instance')
