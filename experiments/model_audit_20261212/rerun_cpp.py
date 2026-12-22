from explore import *
from concurrent.futures import ThreadPoolExecutor
import subprocess as sp,tempfile
root=exp/'sz_replan_20261212'
archive={(k,j,i):(bad,r) for k,j,i,bad,r in read(root/'seedplans.json')}
def run(job):
 k,j=job
 with (root/'input.txt').open() as f:
  lines=sp.check_output([binary,'24000',str(k),str(j)],text=True,stdin=f).splitlines()
 assert len(lines)==32
 ok=0
 for line in lines:
  t=line.split();i=int(t[0]);a=iter(map(int,t[3:]));seq=[[next(a) for _ in range(n)] for n in a]
  assert (float(t[1]),seq)==archive[k,j,i],(k,j,i)
  ok+=float(t[1])==0
 return k,j,len(lines),ok
with tempfile.TemporaryDirectory() as wd:
 binary=Path(wd)/'plan'
 sp.run(['clang++','-O3','-std=c++17',root/'plan.cpp','-o',binary],check=True)
 with ThreadPoolExecutor(3) as workers:
  print('arm seed matched feasible')
  for r in workers.map(run,[(k,j) for k in range(5) for j in range(5)]):print(*r,flush=True)
