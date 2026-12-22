"""Exploratory check after observing the unrestricted paired outcomes.
Protect every freight deadline outcome of the *recombined* separate comparator.
Check if shortening total km must be sacrificed to reduce trips."""
from expanded import *

def guard(s,states,cover,limits,max_k,max_km):
    target=mask(limits)
    win=None
    for m in sorted(states,key=lambda m:(-m.bit_count(),-work(s,m),m)):
        km,paths=states[m]
        need=m^target
        lo=(need.bit_count()+cover.maxn-1)//cover.maxn
        hi=min(need.bit_count()//4,max_k if win is None else win[0])
        for k in range(lo,hi+1):
            value=cover.solve(need,k)
            if value is None or km+value[0]>max_km+1e-8:continue
            extra=tuple(cover.bank[z][1] for z in value[1])
            rank=k,-m.bit_count(),-work(s,m),km+value[0],paths,extra
            if win is None or rank<win:win=rank
            break
    check(win is not None,'no option',s.i)
    return win

def tighter(s,ref,additional):
    limits=commitments(s,ref['cargo'])
    bank=subroutes(s,ref,limits,additional)
    c=Indexed(bank)
    pure=tuple(map(tuple,s.original))
    empty={0:(sum(distance(s.e,z) for z in pure),pure)}
    # Reaching a smaller number or distance under a tighter guard would contradict
    # the previous separate-only minimum on the identical source list.
    k=len(ref['cargo'])
    test=choose(s,limits,empty,c,k)
    check(test[0]==k and abs(test[3]-ref['km'])<1e-6,'separate optimum')
    return limits,c

def run_guard(out):
    files=list(outcomes())
    diag=read(OLD/'sensitivity_a/plans.json')
    source=P/'more_b/paths.jsonl'
    check(sha(source)=='1c5acb5f63f187a69c381049c6b02f1e754f4d78451173560d12652f8ac8114d','source')
    previous=list(map(json.loads,source.read_text().splitlines()))
    summary=[]
    with (out/'paths.jsonl').open('x') as f:
        for s,r,_ in inputs():
            ref=previous[10*s.i+1]
            add=additions(s,files,diag,'expanded')+r['cargo']
            limits,c=tighter(s,ref,add)
            items=previous[s.i*10:s.i*10+2]
            for fixed in (True,False):
                for shift in (0,3,5,10):
                    states=passengers(s,limits,fixed,shift)
                    win=guard(s,states,c,limits,ref['extra'],ref['km'])
                    z=normalize(s,record(s,limits,'shared',fixed,shift,*win[-2:],states))
                    check(z['km']<=ref['km']+1.e-7 and z['ontime']>=ref['ontime'],'extra guards')
                    items.append(z)
            for w in items:
                print(json.dumps(w,allow_nan=False,separators=(',',':')),file=f)
                summary.append({k:v for k,v in w.items() if k not in ('original','cargo','times')})
            if s.i%8==7:print(s.i,c.calls,flush=True)
            f.flush()
            time.sleep(.2)
    table(out/'metrics.csv',summary)
    write(out/'source.json',dict(mode='expanded',guard='late+km',source=sha(source)))

if __name__=='__main__':
    run_guard(outdir(sys.argv[1]))
