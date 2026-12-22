"""Travel and service decomposition, in minutes, with passenger-only projection."""
import sys,hashlib,math,gzip,json,csv,tarfile
from collections import Counter
from pathlib import Path
P=Path(__file__).resolve().parent;E=P.parent;ROOT=E.parent
F=E/'thesis_static_reassign_20261222'
H=E/'thesis_static_temperature_20261222'
G=E/'thesis_static_gate_pairs_20261222'
B=E/'thesis_pair_20261221'
sys.path.insert(0,str(E/'thesis_stage1_20261221'))
from model import evaluate,Scenario
if not __debug__:raise RuntimeError('checks enabled only')
def digest(a):return hashlib.sha256(json.dumps(a,sort_keys=True).encode()).hexdigest()
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def rows(f):
    with f.open(encoding='utf-8-sig')as stream:return list(csv.DictReader(stream))
def table(path,lines):
    with path.open('x',encoding='utf-8-sig',newline='')as stream:
        w=csv.DictWriter(stream,list(lines[0]));w.writeheader();w.writerows(lines)
from functools import lru_cache
@lru_cache(None)
def sums(d):return {x.split('  ',1)[1]:x.split('  ',1)[0]for x in (d/'SHA256SUMS').read_text().splitlines()}
def checked(d,k):
    f=d/k;assert sha(f)==sums(d)[k],str(f)
    return f
def close(a,b):assert abs(a-b)<1e-7,(a,b)
def load_groups(s):
    n=len(s['loc'])//2
    sizes={j:round(s['demand_passenger'][j-1]*15)for j in range(1,n+1)if s['node_type'][j-1]}
    assert all(1<=v<=4 for v in sizes.values())
    assert sum(v<=2 for v in sizes.values())==round(len(sizes)*.8)
    return sizes
def split(actions,n):
    trips=[];r=[]
    for v in actions:
        if v==2*n+1:assert not r
        elif v:r.append(v)
        elif r:trips.append(r);r=[]
    assert not r
    return trips
fields='ride direct drive_extra service_p service_f wait extra projection_delta freight_stop joint gt5'.split()
def replay(s,actions):
    n=len(s['loc'])//2
    y=evaluate(s,actions,Scenario(n,(n+5)//6))
    sz=load_groups(s)
    tw=s['time_windows'];xy=[s['depot']]+s['loc']
    def leg(a,b):return 24*math.dist(xy[a],xy[b])
    served={};n_pax=short=0
    routes=split(actions,n)
    assert len(routes)==y['trips']
    for trip,r in enumerate(routes):
        dep=max(600,60*tw[r[0]-1][0]-leg(0,r[0]))
        close(dep,60*y['departures'][trip])
        t=dep;u=0;rides={};aboard={};cargo=set();paxroute=[]
        for v in r:
            length=leg(u,v);arr=t+length;st=max(arr,tw[v-1][0]*60)
            o=(v-1)%n+1
            for j,row in aboard.items():
                row['travel']+=length;row['wait']+=st-arr
                if cargo and length>0:row['joint']=1
                if v!=j+n:row['service_p' if o in sz else 'service_f']+=3.
            if o in sz:
                paxroute.append(v)
                if v<=n:aboard[o]=dict(pick=st,travel=0.,wait=0.,service_p=0.,service_f=0.,joint=0)
                else:
                    row=aboard.pop(o);direct=leg(o,v);ride=st-row['pick']-3
                    close(ride,y['ride_minutes'][o])
                    close(ride,row['travel']+row['service_p']+row['service_f']+row['wait'])
                    row.update(ride=ride,direct=direct,drive_extra=row.pop('travel')-direct,arrival=st,extra=ride-direct,
                        freight_stop=int(row['service_f']>0),group=sz[o],trip=trip)
                    assert row['drive_extra']>=-1e-8
                    rides[o]=row
            elif v<=n:cargo.add(o)
            else:cargo.remove(o)
            t=st+3;u=v
        assert not aboard and not cargo
        close(t+leg(u,0),60*y['returns'][trip])
        if not rides:continue
        n_pax+=1;short+=int(len(rides)<4)
        # Same departure, passenger order and pickup times, allow waiting at pickups.
        t=dep;u=0
        for v in paxroute:
            o=(v-1)%n+1
            lower=max(t+leg(u,v),60*tw[v-1][0])
            row=rides[o]
            if v<=n:
                assert lower<=row['pick']+1e-8
                st=row['pick']
            else:
                st=lower
                delta=row['arrival']-st
                assert -1e-8<=delta<=row['extra']+1e-8
                if not row['freight_stop']:close(delta,0.)
                row.update(projection_delta=max(0.,delta),gt5=int(delta>5+1e-8))
            u=v;t=st+3
        assert t+leg(u,0)<=60*y['returns'][trip]+1e-8
        assert not served.keys() & rides.keys()
        served.update(rides)
    assert len(served)==y['pax'] and set(served)==set(y['ride_minutes'])
    agg=dict(pax=len(served),people=sum(sz[o] for o in served),pax_input=len(sz),people_input=sum(sz.values()),
             cargo=y['cargo'],timely=y['cargo_ontime'],trips=y['trips'],pax_trips=n_pax,short_projection=short)
    for g in [1,2,3,4]:
        agg['input'+str(g)]=sum(v==g for v in sz.values())
        agg['served'+str(g)]=sum(sz[o]==g for o in served)
    for k in fields:agg[k]=sum(sz[o]*x[k]for o,x in served.items())
    return agg,served
def formal():
    raw=read(checked(F,'full_a/inputs.json'))
    key=lambda a:(int(a['n']),int(a['i']),a['method'],int(a['repeat']))
    source={key(a):a for a in rows(checked(F,'full_a/runs.csv'))}
    prior={key(a):a for a in rows(checked(H,'passengers_a/persons.csv'))}
    files={}
    for name,h in raw.items():
        p=ROOT/name
        if p.parent.parent.name!='raw' or not p.parent.name.isdigit()or len(p.stem.split('_'))!=3:continue
        i,m,j=p.stem.split('_')
        if m not in ('DRL','GA','SA'):continue
        k=int(p.parent.name),int(i),m,int(j)
        assert k not in files
        files[k]=p,h
    assert len(files)==len(source)==len(prior)==8800
    for n in [25,50,100,200]:
        f=E/f'wtc_four_20261221/frozen/n{n}.jsonl.gz'
        assert sha(f)==raw[str(f.relative_to(ROOT))]
        with gzip.open(f)as fp:
            for record in map(json.loads,fp):
                i=record['i'];s=record['sample']
                if i<0:continue
                assert record['n']==n and record['scenario']==digest(s)
                for method in ('DRL','GA','SA'):
                    for j in range(1 if method=='DRL' else 5):
                        k=n,i,method,j
                        p,h=files.pop(k);a=source.pop(k);b=prior.pop(k)
                        buf=p.read_bytes();assert hashlib.sha256(buf).hexdigest()==h
                        d=json.loads(buf);seq=d['best']['actions']
                        assert d['scenario']==a['scenario']==record['scenario']
                        assert digest(seq)==a['plan_sha']==d['best']['audit']['plan_sha']
                        m,r=replay(s,seq)
                        assert all(m[name]==int(b[field])for name,field in zip(['pax','people','pax_input','people_input'],['orders','persons','pax_input','people_input']))
                        assert (m['pax'],m['cargo'],m['timely'],m['trips'])==tuple(int(a[t])for t in ('pax','cargo','ontime_cargo','trips'))
                        yield ('formal',n,i,method,j),m,r
        print('verified',n,len(files),flush=True)
    assert not files and not source and not prior
def run(out,fn):
    out.mkdir();runs=[];seen=set()
    with gzip.open(out/'persons.jsonl.gz','xt',compresslevel=3)as gz:
        for k,m,r in fn():
            assert k not in seen;seen.add(k)
            tag=dict(zip(['pool','n','i','method','rep'],k))
            runs.append(dict(**tag,**m))
            gz.write(json.dumps([k,r],separators=(',',':'))+'\n')
    table(out/'runs.csv',runs)
    print('total',len(runs))
if __name__=='__main__':run(P/sys.argv[1],formal)
