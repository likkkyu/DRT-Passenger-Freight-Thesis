"""Combine with the same frozen freight pool and independently replay the selected plans."""
from enumerate_bus import *
from select20 import assess,valid
import subprocess,tempfile
from contextlib import contextmanager
MODES=['all','before','joint','after','legacy']
CAPS=[0,5,10,15,20,30,60,180]
@contextmanager
def build():
    with tempfile.TemporaryDirectory() as td:
        exe=Path(td)/'turn'
        subprocess.run(['clang++','-std=c++17','-O3','-Wall','-Wextra','-Werror','-pedantic',str(HERE/'turn.cpp'),'-o',str(exe)],check=True)
        yield exe
def enrich(a,b,n,i):
    add=read(HERE/'exhaustive_a'/f'{n}_{i:02d}.json')
    assert add['id']==a['id']
    count=len(a['pool'])
    a['pool'].extend(add['extra'])
    families=collections.defaultdict(list)
    live=[]
    for idx,r in enumerate(a['pool']):
        j=r['host'];mask=31;minutes=60*(r['ret']-r['dep']);extra=0.
        if j>=0:
            extra=minutes=max(0.,60*(r['ret']-b['pax']['returns'][j]))
            path=r['path'];last=path.index(b['original'][j][-1])
            post=sum(path.index(v)>last for v in r['ids'])
            mask=1+2*(post==0)+4*(r['co']==len(r['ids']))+8*(post==len(r['ids']))+16*(idx<count)
        r.update(mask=mask,duration=minutes,delay=extra)
        if j>=0:
            rows=families[j,tuple(r['ids'])]
            if any((y['mask']&mask)==mask and all(y[k]<=r[k] for k in ('duration','energy','km')) and
                   all(y['late'][k]<=r['late'][k] for k in r['late']) for y in rows):continue
            rows.append(r)
        live.append(idx)
    assert live[:count]==list(range(count))
    return live
def duration(a,idx):
    return sum(a['pool'][j]['duration'] for j in idx)
def solve(a,base,live,exe,budget=20000000):
    g={int(k):v for k,v in base['late'].items()};pos={k:j for j,k in enumerate(sorted(g))}
    seq=[len(g),1+max(r['host'] for r in a['pool']),len(live),len(base['idx']),budget]
    for j in live:
        r=a['pool'][j]
        seq.extend([r[k]for k in ('mask','duration','delay','host','km','energy','dep','ret')]+[len(r['ids'])])
        for k in r['ids']:seq.extend([pos[k],r['late'][str(k)]])
    seq.extend(base['idx'])
    start=time.monotonic()
    cp=subprocess.run([str(exe)],input=' '.join(map(str,seq))+'\n',text=True,capture_output=True)
    assert cp.returncode==0,cp.stderr
    s=iter(map(int,cp.stdout.split()))
    info=dict(nodes=next(s),feasible=next(s),incomplete=next(s),seconds=time.monotonic()-start)
    assert not info['incomplete'],info
    def get():return tuple(live[next(s)] for _ in range(next(s)))
    plans=[]
    for mode in MODES:
        for guard in range(2):
            plans.append((mode,guard,'km','threshold',get()))
            for pref in ('km','load'):
                for cap in CAPS:plans.append((mode,guard,pref,cap,get()))
    assert next(s,None)==None
    return info,plans
def main(out):
    log=[];detail=[];chosen=[];t=time.monotonic()
    previous={(int(r['n']),int(r['i'])):r['chosen'] for r in read(BASE/'caps_a/plans.json')}
    with build()as exe:
        for n,i,x,b,a,q in cases():
            base=q['groups']['pure'];live=enrich(a,b,n,i)
            info,plans=solve(a,base,live,exe)
            used={};lookup={};idxref={};pool=a['pool']
            c=assess(a,base['idx']);d=duration(a,c['idx'])
            for mode,h,pref,cap,ids in plans:
                if ids not in used:
                    row=assess(a,ids)
                    assert valid(row,c)
                    idxref[ids]=len(used)
                    z=dict(row,late={str(k):v for k,v in row['late'].items()})
                    measure,items=replay.check(n,i,x,b,pool,z)
                    net=duration(a,ids)-d
                    used[ids]=dict(index=idxref[ids],saved=c['trips']-row['trips'],km=c['km']-row['km'],energy=c['energy']-row['energy'],
                        net_min=net,post=measure['post'],max_min=max(0.,measure['peak_shift']),moved=row['moved'],co=row['co'],
                        timely=row['timely']-c['timely'],peak=c['peak']-row['peak'],util=measure['util'],kgkm=measure['kgkm'],mixed=measure['mixed'])
                    chosen.append(dict(n=n,i=i,id=a['id'],index=idxref[ids],idx=ids))
                v=used[ids];lookup[mode,h,pref,cap]=v
                if h:assert v['net_min']<=1.e-6
                if cap!='threshold':assert v['max_min']<=cap+1e-6
                if mode=='before':assert v['post']==0
                if mode=='joint':assert v['co']==v['moved']
                if mode=='after':assert v['post']==v['moved']
                if mode=='legacy' and not h:
                    if pref=='km' and str(cap) in previous[n,i]:
                        prev=previous[n,i][str(cap)]
                        if cap!='threshold':assert list(ids)==prev,(n,i,cap,ids,prev)
                        else:assert abs(v['max_min']-max(pool[k]['delay']for k in prev))<=1e-6
                    if cap==180 and pref=='load':assert list(ids)==q['groups']['guard_load']['idx']
                detail.append(dict(n=n,i=i,mode=mode,guard=h,pref=pref,cap=cap,**v))
            for m in MODES:
                for h in [0,1]:
                    threshold=lookup[m,h,'km','threshold']
                    assert threshold['saved']==lookup[m,h,'km',180]['saved']
                    for cap in CAPS:
                        u=lookup[m,h,'km',cap]
                        assert u['saved']==lookup[m,h,'load',cap]['saved']
                        assert (threshold['max_min']<=cap+1e-6)==(u['saved']==threshold['saved'])
                        w=lookup['all',0,'km',cap]
                        assert w['saved']>u['saved'] or (w['saved']==u['saved'] and w['km']>=u['km']-1e-6)
            log.append(dict(n=n,i=i,total=len(pool),live=len(live),plans=len(used),**info))
            if i%8==0 or i==31:print(n,i,len(pool),len(live),len(used),round(time.monotonic()-t,2),flush=True)
    table(out/'coverage.csv',log);table(out/'scores.csv',detail);write(out/'selected.json',chosen)
if __name__=='__main__':main(fresh())
