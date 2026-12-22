import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from replay import collect,base,pct,save,fmean,sys,csv
def report():
 rows,details=collect()
 def group(k):return [r for r in rows if r['key']==k]
 result=[];dr=(base/'draws.bin').read_bytes()
 assert len(dr)==640000 and max(dr)==31
 b=[dr[i:i+32] for i in range(0,len(dr),32)]
 for a,c in [('000','ref'),('010','000'),('011','001'),('011','010'),('5free','ref'),('5start','ref'),('5both','ref')]:
  for n in ([1,10] if a.isdigit() else [1]):
   dr2=(base/'rep.bin').read_bytes()
   bs=b if n==1 else [dr2[j:j+32] for j in range(0,len(dr2),32)]
   def vec(k,met):
    r=[group(str(i)+k[1:]) if k.isdigit() else group(k) for i in range(n)]
    assert all([x['scene'] for x in g]==[x['scene'] for x in group('ref')] for g in r)
    return [fmean(x[met] for x in z) for z in zip(*r)]
   for metric in ['fleet0','fleet','fleet10','ok','cargo']:
    v=[round(x-y,8) for x,y in zip(vec(a,metric),vec(c,metric))]
    q=[sum(v[z] for z in indices)/32 for indices in bs]
    result.append(dict(plan=a,baseline=c,seeds=n,metric=metric,mean=fmean(v),lo=pct(q,.025),hi=pct(q,.975),
                  pos=sum(x>0 for x in v),zero=v.count(0),neg=sum(x<0 for x in v)))
 tab=[['权限组合','车次','周转0分','周转5分','周转10分','原趟货单','增开货单']]
 orig=[]
 for k,name in zip(['ref','000','001','010','011'],['仅载客','原趟保序','原趟重排','增开保序','增开重排']):
  g=group(k)
  def num(f):return sum(x[f] for x in g)
  def mean(f):return f'{num(f)/32:.3f}'
  tab.append([name,f"{(num('orig')+num('add'))/32:.3f}",mean('fleet0'),mean('fleet'),mean('fleet10'),*[str(num(j))+'／'+str(num(j+'ok')) for j in ('old','new')]])
  if k=='ref':continue
  orig.extend([mean(f) for f in ('old','new','add','oldkm','newkm','km','wait','wait90','ride','ride90')]+[str(num('old')),str(num('shared')),str(num('old')-num('shared')),f"{num('overkm')*100/num('oldkm'):.2f}"])
 for k in ['0free','0start','0both','5free','5start','5both']:
  g=group(k)
  orig.extend([str(num(f)) for f in ('cargo','ok','shared','early','late')])
 with (base/'paper.csv').open(encoding='utf-8-sig') as f:
  x=next(csv.reader(f))
  assert len(orig)==len(x)==86
  assert orig==x,[(i,a,b)for i,(a,b)in enumerate(zip(x,orig)) if a!=b]
 if '--export' in sys.argv:
  save('pairs.csv',result);save('table_h.csv',[dict(zip(tab[0],r)) for r in tab[1:]])
 else:
  for fn,rr in [('scenes',rows),('trips',details),('pairs',result),('table_h',[dict(zip(tab[0],r)) for r in tab[1:]])]:
   with (base/(fn+'.csv')).open(encoding='utf-8-sig') as f:
    assert list(csv.DictReader(f))==[{k:str(v) for k,v in row.items()}for row in rr],fn
 print('86 values confirmed,',len(rows),'plans,',len(details),'trips')
 for line in tab:print(*line)
 for r in result:
  if r['metric'] in ('fleet','ok') or r['plan']=='010':print(*r.values())
 return tab
if __name__=='__main__':report()
