"""Diagnostic anchor only; no network. Repeat the existing passenger scheduling rule at n=100,200."""
from pathlib import Path
import sys,math,json,hashlib,time,csv,tarfile,collections,itertools
D=Path(__file__).resolve().parent;E=D.parent;ROOT=E.parent
A=E/'thesis_static_dispatch_audit_20261222';P=E/'thesis_pair_20261221';F=E/'wtc_four_20261221/frozen'
sys.path[:0]=list(map(str,[A,P]))
from archive import RouteEngine,best_insertion,Scenario,evaluate,table,read,write,sha,load
from audit_pairs import cases,Splits,seeds
from route_engine import split_actions
if not __debug__:raise ValueError('assertions required')
def new():
    out=D/sys.argv[1];assert out.parent==D;out.mkdir();return out
def rows(p):
    with p.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def manifest(dir):
    return {name:h for h,name in [s.split('  ',1)for s in (dir/'SHA256SUMS').read_text().splitlines()]}
def pairs():
    h=manifest(P)
    for q in ('snapshot_final.tar.gz','audit_pairs.py','n100_samples.pt','n200_samples.pt','final/routes.csv'):
        assert sha(P/q)==h[q]
    with tarfile.open(P/'snapshot_final.tar.gz')as z:
        def original(s):return json.load(z.extractfile(f'pairs/{s}.json'))
        assert original('protocol')['development']==713020003
        for n,models in [(100,['e10','e9']),(200,['e6','e7'])]:
            data=cases(P/f'n{n}_samples.pt')
            ids=Splits(seeds(1)).add('development',data)
            assert len(ids)==32 and ids==original(f'n{n}/splits')['development']
            for i,x in enumerate(data):
                raw={}
                for m in models+['TW','NN']:
                    v,=original(f'n{n}/{m}_{i:02d}')['rows']
                    assert v['id']==ids[i]
                    raw[m]=v
                yield n,i,ids[i],x,raw
def engine(n,x,vehicles=None):
    ix=read(F/'index.json');path=ix['config'][str(n)]
    assert sha(ROOT/path)==ix['inputs'][path]
    cfg=read(ROOT/path)
    return RouteEngine(x,cfg['config'],cfg['profile'],vehicles)
def build(e,passenger=True):
    n=e.n
    order=sorted((k for k in range(1,n+1) if bool(e.s['node_type'][k-1])==passenger),key=lambda k:(e.s['time_windows'][k-1][1],k))
    rr=[]
    for k in order:
        z=best_insertion(e,rr,k)
        if z is not None:rr=z
    while any(len(r)<8 for r in rr):
        j=min((j for j,r in enumerate(rr)if len(r)<8),key=lambda j:(len(rr[j]),j))
        for k in rr.pop(j):
            if k<=n:
                z=best_insertion(e,rr,k,existing_only=True)
                if z is not None:rr=z
    assert e.cost(rr) is not None
    return rr
def main(out):
    hist=[];t=time.monotonic()
    for i,b,e in load():
        result=build(e)
        assert [list(r)for r in result]==b['original'],(i,b.keys())
        hist.append(dict(i=i,n=50,trips=len(result),accepted=sum(map(len,result))//2))
    assert len(hist)==64
    table(out/'prior.csv',hist)
    log=[]
    for n,i,key,x,_ in pairs():
        a=engine(n,x);b=build(a)
        spec=Scenario(n,a.k)
        ids={k for r in b for k in r if k<=n}
        pax=evaluate(x,a.actions(b),spec,ids)
        assert pax['pax']==len(ids) and not pax['cargo']
        c=engine(n,x,a.k-len(b));d=build(c,False)
        full=evaluate(x,a.actions(b+d),spec,ids)
        assert full['pax']==len(ids)and full['cargo']==sum(map(len,d))//2
        write(out/f'{n}_{i:02d}.json',dict(n=n,i=i,id=key,original=b,extra=d,pax=pax,full=full))
        log.append(dict(n=n,i=i,id=key,pax=len(ids),pax_out=pax['pax_rejected'],trips=len(b),extra=len(d),
            cargo=full['cargo'],rejected=full['cargo_rejected'],ontime=full['cargo_ontime'],km=full['km'],energy=full['energy_kwh'],
            eval_pax=a.evaluations,eval_freight=c.evaluations))
        if i%8==0 or i==31:print(n,i,round(time.monotonic()-t,1),flush=True)
    assert len(log)==64
    table(out/'baseline.csv',log)
    files=[P/'SHA256SUMS',P/'snapshot_final.tar.gz',P/'audit_pairs.py',P/'final/routes.csv',A/'archive.py',A/'inputs/scenarios.json',
           E/'thesis_static_lab_20261221/guard.py',E/'audit_v2_20261126/cached_insertion.py',E/'hard4_lns_20261106/route_engine.py',
           E/'thesis_stage1_20261221/model.py',F/'index.json']
    files.extend(P/f'n{n}_samples.pt'for n in [100,200])
    files.extend(ROOT/read(F/'index.json')['config'][str(n)] for n in [100,200])
    write(out/'inputs.json',{str(f.relative_to(ROOT)):sha(f)for f in files})
if __name__=='__main__':main(new())
