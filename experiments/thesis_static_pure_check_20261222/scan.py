"""Read-only diagnostic on previously selected passenger manifests."""
from pathlib import Path
import sys,subprocess,tempfile,time,math,json,csv
from collections import defaultdict
D=Path(__file__).resolve().parent
EQ=D.parent/'thesis_static_equal_service_20261222'
sys.path.insert(0,str(EQ))
from cover import inputs,commitments,distance,check,read,write,table,sha,ids,record,mask
from verify_schedules import validate,earliest
from expanded import normalize
def outdir(name):
    p=D/name
    check(p.parent==D and not p.exists(),'new name')
    p.mkdir()
    return p
def data():
    for line in (EQ/'SHA256SUMS').read_text().splitlines():
        h,f=line.split('  ',1)
        check(sha(EQ/f)==h,f)
    stock=list(map(json.loads,(EQ/'guard_a/paths.jsonl').read_text().splitlines()))
    for s,b,_ in inputs():
        i=s.i
        ref,*arms=stock[10*i+1:10*i+10]
        check(ref['mode']=='separate' and all(a['i']==i for a in arms),'ids')
        limits=commitments(s,ref['cargo'])
        check(set(limits)==set(map(int,b['limits'])),'common contract')
        yield s,{**b,'limits':limits},[ref,*arms]
def needed(r):return tuple(sorted(k for t in r['cargo'] for k in t if k<=50))
def send(s,b):
    x=s.e.s
    guards=b['limits']
    vals=[600,960,0]
    for j,(lo,hi) in enumerate(x['time_windows'],1):
        vals.extend([60*lo,60*hi+guards.get(j-50,0),round(x['demand_cargo'][j-1]*20)])
    vals.extend(v for r in s.e.distance for v in r)
    return ' '.join(map(str,vals))
def readresult(s,base,orders,k,line):
    a=iter(line.split())
    calls,it,km,miss,n=int(next(a)),int(next(a)),float(next(a)),int(next(a)),int(next(a))
    routes=[[int(next(a)) for j in range(int(next(a)))] for _ in range(n)]
    check(not list(a) and calls>0,'parse')
    if routes:
        check(it>=0 and len(routes)==k and min(map(len,routes))>=8,'trips')
        check(tuple(sorted(z for r in routes for z in r if z<=50))==orders,'orders')
        check(abs(sum(distance(s.e,r) for r in routes)-km)<1e-7,'distance')
        times=commitments(s,routes)
        check(all(t<=base['limits'][i]+1e-8 for i,t in times.items()),'guard')
    else:check(it<0,'empty')
    return dict(k=k,km=km if n else None,found_at=it,calls=calls,missed_best_state=miss,routes=routes)
def run(out,budget,seed,lo,hi):
    t=time.monotonic()
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'probe'
        subprocess.run(['clang++','-std=c++17','-O3','-Wall','-Wextra','-pedantic',str(D/'witness.cpp'),'-o',str(exe)],check=True)
        with (out/'trial.jsonl').open('x') as f:
            total=0
            for s,b,plans in data():
                if not lo<=s.i<hi:continue
                tasks={}
                for a in plans:
                    sub=needed(a)
                    if not sub:continue
                    if sub not in tasks or (a['extra'],a['extra_km'])<(tasks[sub]['extra'],tasks[sub]['extra_km']):tasks[sub]=a
                shared=send(s,b)
                jobs=[]
                commands=[]
                for orders in sorted(tasks):
                    r=tasks[orders]['cargo']
                    info=[len(r)]
                    for path in r:info.extend([len(path),*path])
                    for k in range(1,min(plans[0]['extra'],len(orders)//4)+1):
                        jobs.append((orders,k))
                        commands.append(' '.join(map(str,[seed+s.i,len(orders),k,budget,*orders,shared,*info])))
                a=subprocess.run([str(exe)],input='\n'.join(commands)+'\n',capture_output=True,text=True,check=True)
                check(len(a.stdout.splitlines())==len(jobs),'rows')
                for (o,k),line in zip(jobs,a.stdout.splitlines()):
                    w=readresult(s,b,o,k,line)
                    print(json.dumps(dict(i=s.i,orders=o,**w),separators=(',',':')),file=f)
                    total+=1
                f.flush()
                if s.i%4==3 or s.i==hi-1:print(s.i,total,round(time.monotonic()-t,2),flush=True)
    write(out/'run.json',dict(source=sha(EQ/'SHA256SUMS'),algorithm=sha(D/'witness.cpp'),driver=sha(D/'scan.py'),
        compiler=subprocess.check_output(['clang++','--version'],text=True).splitlines()[0],steps=budget,seed=seed,
        start=lo,end=hi,jobs=total,seconds=time.monotonic()-t))
if __name__=='__main__':run(outdir(sys.argv[1]),*map(int,sys.argv[2:]))
