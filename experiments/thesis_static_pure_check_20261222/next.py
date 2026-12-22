from scan import *
def main(out,budget):
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'cut'
        subprocess.run(['clang++','-std=c++17','-Wall','-Wextra','-O3',str(D/'next.cpp'),'-o',str(exe)],check=True)
        rows=[]
        for s,b,plans in sorted(data(),key=lambda q:([32,26,29,22,12,20,2,3].index(q[0].i) if q[0].i in [32,26,29,22,12,20,2,3] else 100)):
            if s.i not in [32,26,12,20,22,29,2,3]:continue
            order=sorted(b['limits'])
            n=len(order)
            nodes=[0]+order+[k+50 for k in order]
            vals=[s.i,n,budget,0,360001]
            for k in nodes[1:]:
                l,h=s.e.s['time_windows'][k-1]
                vals.extend([math.floor((60*l-600)*1000)-1,math.ceil((60*h-600+b['limits'].get(k-50,0))*1000)+1])
            vals.extend(max(0,math.floor(2400*s.e.distance[a][c])-1) for a in nodes for c in nodes)
            a0=read(D/('proof_b' if s.i in [2,3,29] else 'proof_c')/f'obstructions_{s.i}.json')
            check(order==a0['orders'],'ordering')
            vals.extend([len(a0['cuts']),*a0['cuts']])
            t=time.monotonic()
            r=subprocess.run([str(exe)],input=' '.join(map(str,vals)),text=True,capture_output=True,check=True)
            i,m,work,left,num,*cuts=map(int,r.stdout.split())
            check(i==s.i and n==m and len(cuts)==num,'result')
            check(f"start {i} {a0['remaining']}" in r.stderr,'remaining')
            print(i,work,left,num,round(time.monotonic()-t,2),flush=True)
            write(out/f'obstructions_{i}.json',dict(i=i,orders=order,cuts=cuts,remaining=left,nodes=work,budget=budget))
            rows.append(dict(i=i,n=n,budget=budget,nodes=work,left=left,cuts=num,elapsed=time.monotonic()-t))
        table(out/'summary.csv',rows)
if __name__=='__main__':main(outdir(sys.argv[1]),int(sys.argv[2]))


