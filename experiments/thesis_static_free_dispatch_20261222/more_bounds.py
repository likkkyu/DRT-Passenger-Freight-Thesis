from proof import *
def run(out,budget,ids):
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'cut'
        compile_cpp(OLD/'next.cpp',exe)
        rows=[]
        for s,b,g,p,t in dataset():
            if s.i not in ids:continue
            orders=sorted(t)
            check(not any(t.values()),'on-time domain')
            args=payload(s,{**b,'limits':t},budget,dict(i=s.i,cuts=[],orders=orders))
            t0=time.monotonic()
            r=subprocess.run([str(exe)],text=True,input=args,capture_output=True,check=True)
            i,m,work,left,num,*cuts=map(int,r.stdout.split())
            check(i==s.i and m==len(orders) and len(cuts)==num,'parse')
            row=dict(i=i,n=m,nodes=work,budget=budget,remaining=left,ncuts=num,seconds=time.monotonic()-t0)
            write(out/f'obstructions_{i}.json',dict(**row,orders=orders,cuts=cuts))
            print(row,flush=True)
            rows.append(row)
        table(out/'summary.csv',rows)
if __name__=='__main__':run(fresh(sys.argv[1]),int(sys.argv[2]),list(map(int,sys.argv[3:])))
