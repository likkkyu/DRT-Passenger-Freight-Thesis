from guard import *
def run():
 p=read(D/'data/profile.json')
 c=setup(p,575)
 folder=D/'bridge'
 folder.mkdir(exist_ok=True)
 for i,x in enumerate(dataset('test')):
  dest=folder/f'{i:02d}.json'
  if dest.exists():continue
  rows={}
  for label in ['deadline']+[f'{arm}_{s}' for arm in ('base','zero') for s in (1234,4321,8765)]:
   a=read(D/'test_work'/f'{i:02d}_{label}.json')['raw']['actions'] if label!='deadline' else []
   for limit in [5,None]:
    rows[f'{label}_{limit}']=operate(x,a,c,p,limit)
  assert all(r['original']==rows['deadline_5']['original'] for r in rows.values())
  dump(dest,rows)
  if i%8==0:print(i,flush=True)
if __name__=='__main__':run()
