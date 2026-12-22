from review import *
def main(out,source,cap,targets):
    stats=[]
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'residual'
        subprocess.run(['clang++','-std=c++17','-O3','-Wall','-Wextra','-pedantic',str(D/'exact.cpp'),'-o',str(exe)],check=True)
        for s,b,group in sorted(data(),key=lambda r:-r[0].i):
            if s.i not in targets:continue
            f=D/source/f'obstructions_{s.i}.json'
            proof=read(f)
            orders=sorted(b['limits'])
            check(proof['orders']==orders and proof['i']==s.i,'orders')
            x=s.e.s
            a=[s.i,len(orders),len(proof['cuts']),cap,600,960]
            nd=[0]+orders+[v+50 for v in orders]
            for k in nd[1:]:
                l,h=x['time_windows'][k-1]
                a.extend([l*60,h*60+b['limits'].get(k-50,0)])
            a.extend(2.4*s.e.distance[v][w] for v in nd for w in nd)
            a.extend(proof['cuts'])
            t=time.monotonic()
            p=subprocess.run([str(exe)],text=True,input=' '.join(map(str,a)),stdout=subprocess.PIPE,check=True)
            z=iter(p.stdout.split())
            i,left,done,possible,visits=[int(next(z)) for _ in range(5)]
            check(s.i==i and left==proof['remaining'],'two-way')
            km=float(next(z))
            r=[[nd[int(next(z))] for _ in range(int(next(z)))] for _ in range(2)]
            if possible:
                total,times=verify(s,b,r,orders)
                check(abs(km-total)<1e-7,'mileage')
            stats.append(dict(i=i,n=len(orders),left=left,done=done,possible=possible,nodes=visits,
                  cap=cap,km=km if possible else None,old_max=group[0]['extra_km'],seconds=time.monotonic()-t))
            print(stats[-1],flush=True)
            write(out/f'check_{i}.json',dict(**stats[-1],paths=r))
        check(len(stats)==len(targets),'number')
        table(out/'details.csv',stats)
if __name__=='__main__':main(outdir(sys.argv[1]),sys.argv[2],int(sys.argv[3]),list(map(int,sys.argv[4:])))
