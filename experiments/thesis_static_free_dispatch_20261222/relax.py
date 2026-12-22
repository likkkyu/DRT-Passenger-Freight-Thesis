from flex_probe import *
def main(out,steps,ids):
    items={s.i:(s,b,g,p,t) for s,b,g,p,t in dataset() if s.i in ids}
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'relax'
        compile_cpp(HERE/'relax.cpp',exe)
        for i in ids:
            s,b,g,p,t=items[i]
            orders=sorted(t)
            for free in (1,0):
                seed=26122350+i
                data_in=' '.join(map(str,[seed,len(orders),steps,free,*orders,send(s,{**b,'limits':t})]))
                t0=time.monotonic()
                r=subprocess.run([str(exe)],text=True,input=data_in,capture_output=True,check=True)
                z=iter(r.stdout.split())
                violations,calls,at=float(next(z)),int(next(z)),int(next(z))
                paths=[[int(next(z)) for _ in range(int(next(z)))] for _ in range(2)]
                details=verify_free(s,t,paths,orders,free) if violations<1e-9 else []
                result=dict(i=i,seed=seed,steps=steps,free=free,at=at,violations=violations,calls=calls,seconds=time.monotonic()-t0,
                    km=sum(q['km'] for q in details) if details else None,details=details,unverified=[] if details else paths)
                write(out/f'r_{i}_{free}.json',result)
                print(i,free,violations,at,result['km'],result['seconds'],flush=True)
if __name__=='__main__':main(fresh(sys.argv[1]),int(sys.argv[2]),list(map(int,sys.argv[3:])))
