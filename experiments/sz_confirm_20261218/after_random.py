import sys, csv, json
from pathlib import Path
import stage1 as s
from multiprocessing import Pool
D=Path(__file__).resolve().parent
def init():
 if 'formal' not in sys.argv:sys.argv.append('formal')
 s.init()
 global source
 source={(int(z['scene']),z['key']):z for z in csv.DictReader(open(D/'ablate.csv')) if z['group']=='random'}
 assert len(source)==192
def one(i):
 path=D/'random_plans'/f'{i}.json'
 assert not path.exists()
 def saved(sub,n,m):
  z=source[i,k]; q=json.loads(z['actions']);assert int(z['n'])==n
  clean,f=s.MCVRPPDTW._sanitize_underfilled_dispatches(s.torch.tensor([q]),n,4)
  assert int(f[0])==int(z['forced'])
  return s.split_actions(clean[0].tolist(),n),int(f[0]),q
 orig=s.nn;result={}
 try:
  s.nn=saved
  for k in s.M:
   x=s.plan(i,k)
   assert x['initial']['completed']==int(source[i,k]['completed']) and x['steps']==50
   result[k]=x
 finally:s.nn=orig
 path.write_text(json.dumps(result,allow_nan=False))
 return i
if __name__=='__main__':
 with Pool(4,initializer=init) as w:
  for j,i in enumerate(w.imap_unordered(one,range(288,352))):print(j+1,i,flush=True)
