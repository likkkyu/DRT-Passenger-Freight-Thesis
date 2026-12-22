from reassign import inputs,g
import subprocess as sp,tempfile,gzip,shutil
def build(z):
 r=sorted(z['tar']);ids=[0]+[w for v in r for w in [v,v+50]]
 yield [z['i'],len(z['ref']),len(r)]
 yield [z['dep'][k] for k in range(len(z['ref']))]
 for v in r:yield [v,z['p'][v],z['tar'][v],min(z['hi'][v],z['tar'][v]+5)+.006,z['bound'][v],z['lo'][v+50]]
 for u in ids:
  for v in ids:yield [z['d'][u][v],z['m'][u][v]]
with tempfile.TemporaryDirectory() as temp:
 from pathlib import Path
 exe=Path(temp)/'enumerate'
 sp.run(['c++','-std=c++17','-O3',str(g/'routes.cpp'),'-o',str(exe)],check=True)
 with (g/'columns.log').open('w') as log,(Path(temp)/'routes').open('wb') as stream:
  sp.run([str(exe)],input=''.join(' '.join(map(str,row))+'\n' for z in inputs() for row in build(z)).encode(),stdout=stream,stderr=log,check=True)
 with (Path(temp)/'routes').open('rb') as f,gzip.open(g/'routes.gz','wb') as out:shutil.copyfileobj(f,out)
