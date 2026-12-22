from pathlib import Path
import sys,math,subprocess,tempfile,json,tarfile,time
from collections import Counter
from contextlib import contextmanager
P=Path(__file__).resolve().parent
MECH=P.parent/'thesis_static_mechanisms_20261222'
SRC=P.parent/'thesis_static_mac_close_20261222'
sys.path.insert(0,str(MECH))
from dataio import Archive,check,sha,digest,table,rows
from slack import PAIR,samples,measures
from delay import average,compare,COMP
PHASES='ABC'

def output(name):
    path=P/name
    check(path.parent==P and not path.exists(),'choose unused directory')
    path.mkdir()
    return path

def freeze():
    check(sha(P/'protocol.md')=='8c9bedb97ca80e376886e64bfaca117020d15c3fdaa6331d61b37a2eec1a404d','design')
    for d in (MECH,SRC):
        for line in (d/'SHA256SUMS').read_text().splitlines():
            h,f=line.split('  ',1)
            check(sha(d/f)==h,'changed',f)

def cases(source):
    if source=='formal':
        a=Archive(SRC/'closed')
        for n in (200,100,50,25):
            for i,x in a.scenarios(n):
                yield n,i,x,{(m,j):a.winner(n,i,m,j) for m in ('DRL','GA','SA')
                             for j in range(1 if m=='DRL' else 5)}
    elif source=='dev':
        meta=json.loads((PAIR/'final/audit.json').read_text())
        path=PAIR/'snapshot_final.tar.gz'
        check(sha(path)==meta['snapshot_sha256'],'dev')
        with tarfile.open(path) as z:
            for n,arms in [(200,('e6','e7','NN','TW')),(100,('e10','e9','NN','TW'))]:
                data=PAIR/f'n{n}_samples.pt'
                check(sha(data)==meta['scales'][str(n)]['sample_sha256'],'input')
                for i,x in enumerate(samples(data)):
                    def get(m):
                        with z.extractfile(f'pairs/n{n}/{m}_{i:02d}.json') as f:
                            r,=json.load(f)['rows']
                            return r
                    yield n,i,x,{(m,0):get(m) for m in arms}
    else:raise ValueError(source)

def trips(n,seq):
    t=[]
    for a in seq:
        if a==2*n+1:check(not t,'reject')
        elif a==0:
            if t:yield t
            t=[]
        else:t.append(a)
    check(not t,'end')

class Instance:
    def __init__(self,x,n):
        self.n=n
        self.xy=[x['depot'],*x['loc']]
        self.tw=[[0,0]]+x['time_windows']
        self.pax=[0]+[round(15*h) for h in x['demand_passenger']]
        self.kg=[0]+[round(20*f) for f in x['demand_cargo']]
        self.cache={}
    def d(self,i,j):
        k=i,j
        if k not in self.cache:self.cache[k]=math.dist(self.xy[i],self.xy[j])*10
        return self.cache[k]
    def replay(self,path,base=None,mode=None):
        n=self.n
        prev=h=f=0
        t=depart=base['depart'] if base else max(10.,self.tw[path[0]][0]-self.d(0,path[0])/25)
        km=energy=hold=0.
        onboard=set()
        times={}
        delays={}
        for a in path:
            leg=self.d(prev,a)
            km+=leg
            energy+=leg*.18*(1+(65*h+f)/10000)
            arr=t+leg/25
            lo,hi=self.tw[a]
            start=max(arr,lo)
            if base and self.pax[a]:
                target=base['times'][a]
                check(start<=target+1e-12,'pax changed')
                hold+=max(0.,target-start)*60
                start=target
            if a<=n:
                check(a not in onboard and start<=hi+1e-12,'pickup')
                onboard.add(a)
            else:
                onboard.remove(a-n)
                if not self.pax[a]:
                    delays[a]=max(0.,arr-hi)*60
                    if base and mode!='C':
                        check(start<=base['times'][a]+1e-12,'cargo later')
                else:
                    ride=start-times[a-n]-.05
                    check(start<=hi+1e-12 and ride<=min(70/60,.5+self.d(a-n,a)/25)+1e-12,'ride')
            times[a]=start
            h+=self.pax[a]
            f+=self.kg[a]
            check(0<=h<=15 and 0<=f<=20 and len(onboard)<=6,'capacity')
            prev=a
            t=start+.05
        km+=self.d(prev,0)
        energy+=self.d(prev,0)*.18
        end=t+self.d(prev,0)/25
        check(not onboard and h==f==0 and 10<=depart and end<=min(16.,depart+3)+1e-12
              and len(path)==len(times)>=8,'trip')
        if base:
            check(times.keys()==base['times'].keys(),'identity')
            core=lambda nodes:[a for a in nodes if self.pax[a] or (mode=='A' and a<=n)]
            check(core(times)==core(base['times']),'order')
            if mode!='C':check(end<=base['end']+1e-12 and km<=base['km']+1.e-9,'resource')
        return dict(depart=depart,end=end,km=km,energy=energy,hold=hold,times=times,delays=delays,
                    count=sum(t>0 for t in delays.values()),minutes=sum(delays.values()))
    def request(self,path,r):
        p=[0]+path
        v=[len(path),r['depart'],r['end'],r['km']]
        for a in path:
            v.extend([self.pax[a],self.kg[a],1 if a<=self.n else -1,0 if a<=self.n else p.index(a-self.n),
                      *self.tw[a],r['times'][a]])
        v.extend(self.d(i,j) for i in p for j in p)
        return ' '.join(map(str,v))
    def run(self,exe,queue):
        if not queue:return {}
        q='\n'.join(self.request(list(path),r) for path,r in queue.items())+'\n'
        ans=subprocess.run([exe],input=q,text=True,capture_output=True,check=True)
        lines=ans.stdout.splitlines()
        check(len(lines)==3*len(queue),'missing solver output')
        result={}
        for index,(path,b) in enumerate(queue.items()):
            group={}
            old=b['count']
            for k,m in enumerate(PHASES):
                calls,count,minutes,km,*ids=lines[index*3+k].split()
                seq=[path[int(j)-1] for j in ids]
                y=self.replay(seq,b,m)
                check(y['count']==int(count)<=old and abs(y['minutes']-float(minutes))<1e-7 and
                      abs(y['km']-float(km))<1e-7,'score')
                old=y['count']
                if old==b['count'] and y['minutes']>=b['minutes']-1.e-8:
                    y,seq=b,list(path)
                group[m]=seq,y,int(calls)
            result[path]=group
        return result

@contextmanager
def compiled():
    with tempfile.TemporaryDirectory() as td:
        exe=Path(td)/'inside'
        subprocess.run(['clang++','-std=c++17','-O3','-ffp-contract=off',str(P/'inside.cpp'),'-o',str(exe)],check=True)
        yield exe
