"""Compare native enumeration counts with independent Python expansion.
Rebuild every successful prefix via the archived route engine and final insertion."""
from reach import *
import tempfile,subprocess,time

def mask(v):
    return sum(1<<k for k in v)

def expand(exe,s,states):
    e=s.e
    check(all(e.c[k]==v for k,v in dict(ALPHA_ENERGY=1.,ALPHA_DELAY=2.5,ALPHA_VEHICLE=3.,
        ELECTRICITY_PRICE=1.,ALPHA_REJECT=575.,VEHICLE_COST=20.,CARGO_DELAY_COST=.06,
        CARGO_DELAY_COST_30_60=.18,CARGO_DELAY_COST_60_PLUS=.36,
        CARGO_DELAY_TIER1_MIN=30,CARGO_DELAY_TIER2_MIN=60,AREA_SIZE=10,VEHICLE_SPEED=25,
        SERVICE_TIME=.05,ENERGY_BASE=.18,CARGO_CAPACITY=20,CARGO_UNIT_WEIGHT_KG=1,
        ENERGY_WEIGHT_REF=10000,HARD_CARGO_PICKUP_TIMEWINDOW=True,MAX_TRIP_TIME=3,
        OPERATION_START=10,OPERATION_END=16).items()) and e.profile['vehicle_cost_norm']==180,'constants')
    lines=[s.i,s.K,mask(s.must),mask(s.due),e.profile['energy_cost_raw'],e.profile['cargo_delay_cost_raw']]
    for row in e.distance:lines.extend(row)
    for (lo,hi),v in zip(e.s['time_windows'],e.s['demand_cargo']):
        lines.extend((lo,hi,v))
    lines.extend([len(s.goods),*s.b['goods'],len(s.b['extra'])])
    for r in s.b['extra']:
        check(e.route(r) and all((a-1)%50+1 in s.goods for a in r),'extra')
        lines.extend([len(r),*r])
    lines.extend([len(states),*states])
    res=subprocess.run([exe],input=' '.join(map(str,lines))+'\n',text=True,capture_output=True,check=True)
    return res.stdout.splitlines()

def replay_prefix(s,shared,extra,optional):
    used=s.goods.intersection(v for r in shared for v in r)
    for z in extra:
        choices=dict(candidates(s,used))
        check(z in choices,'not allowed')
        used=used|choices[z]
    check(bool(candidates(s,used))==optional and len(extra)<s.K,'terminal class')
    remaining=[k for k in s.b['goods'] if k not in used]
    result=list(extra)
    for k in remaining:
        trial=best_insertion(s.e,result,k,existing_only=True)
        if trial is not None:
            result=trial
    rs=list(shared)+result
    value=s.verify(rs,record_exception=True)
    check(value['added']<s.K,'no improvement')
    return dict(routes=rs,**{k:v for k,v in value.items() if not isinstance(v,frozenset)})

def main(out,exe):
    with (D/'counts_a/cases.csv').open(encoding='utf-8-sig') as f:
        reference=list(csv.DictReader(f))
    totals=[]
    examples=[]
    with (out/'records.jsonl').open('x') as f:
        for i,b,e in load():
            s=Case(i,b,e)
            states={mask(g):v[1] for g,v in merge(s).items() if len(g)>=s.H}
            lines=expand(exe,s,states)
            _,ix,t0,t1,w0,w1,cache=lines[-1].split()
            check(int(ix)==i and reference[i]['forced']==t0 and reference[i]['optional']==t1,'count',i)
            check(len(lines)==1+int(w0)+int(w1),'matches')
            valid=[0,0]
            best={}
            for line in lines[:-1]:
                kind,idx,op,m,*paths=line.split()
                check(kind=='W' and int(idx)==i,'id')
                op=int(op)
                extra=tuple(tuple(map(int,p.rstrip(',').split(','))) for p in paths)
                shared=states[int(m)]
                replay=replay_prefix(s,shared,extra,bool(op))
                row=dict(i=i,optional=op,before=s.K,early_extra=extra,**replay)
                print(json.dumps(row,separators=(',',':')),file=f)
                valid[op]+=replay['strict']=='ok'
                key=(replay['strict']!='ok',replay['added'],-replay['work'],-replay['ontime'],-replay['total'],replay['km'])
                if op not in best or key<best[op][0]:
                    best[op]=(key,row)
            examples.extend(v[1] for v in best.values())
            totals.append(dict(i=i,K=s.K,natural=t0,optional=t1,natural_win=int(w0),optional_win=int(w1),
                    strict_natural=valid[0],strict_optional=valid[1],cache=cache))
            if len(lines)>1 or i%16==15:print(i,t0,t1,w0,w1,valid,flush=True)
            time.sleep(.04)
    table(out/'summary.csv',totals)
    write(out/'examples.json',examples)

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'terminal'
        subprocess.run(['clang++','-std=c++17','-O2','-ffp-contract=off',str(D/'terminal.cpp'),'-o',str(exe)],check=True)
        main(folder(sys.argv[1]),exe)
