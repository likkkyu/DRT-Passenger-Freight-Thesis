"""Join running training jobs (optional pid list in arm order), then validate and confirm."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import subprocess,sys,os,time
D=Path(__file__).resolve().parent
def launch(log,script,*args):
 with (D/log).open('a') as stream:
  subprocess.run([sys.executable,'-B',str(D/script),*args],check=True,stdout=stream,stderr=subprocess.STDOUT)
def join(job):
 pid,label=job
 while pid:
  try:os.kill(pid,0)
  except ProcessLookupError:break
  time.sleep(5)
 if label=='zero':
  assert len(list((D/'validation_raw').glob('*_zero_*.json')))==96
  return
 assert (D/label/'step64.pt').exists(),label
 launch(label+'.val.log','eval.py','validation','raw','32',label)
 print('validated',label,flush=True)
def work(labels):
 launch(labels[0]+'.work.log','eval.py','test','work','64',*labels)
 print('tested',labels,flush=True)
if __name__=='__main__':
 if not (D/'lock.json').exists():
  jobs=['base_1234','base_4321','base_8765','new_1234','low_1234','high_1234','zero']
  pids=list(map(int,sys.argv[1:])) or [0]*len(jobs)
  assert len(pids)==len(jobs)
  with ThreadPoolExecutor(7) as pool:list(pool.map(join,zip(pids,jobs)))
  launch('validation.txt','analyze.py','train','validation')
  launch('freeze.log','lock.py')
 print('locked',flush=True)
 with ThreadPoolExecutor(4) as pool:
  list(pool.map(work,[['base_1234','zero_1234'],['base_4321','zero_4321'],['base_8765','zero_8765'],['nearest','insertion']]))
 launch('test.txt','analyze.py','test')
 launch('bridge.log','bridge.py')
 launch('bridge.txt','analyze.py','bridge')
 launch('timer.log','eval.py','test','time','8')
 launch('time.txt','analyze.py','time')
 print('finished',flush=True)
