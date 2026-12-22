from scan import *
def main(out,source,targets):
    stats=[]
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'verify'
        subprocess.run(['clang++','-std=c++17','-O3','-Wall','-Wextra','-pedantic',str(D/'independent.cpp'),'-o',str(exe)],check=True)
        for s,b,group in data():
            if s.i not in targets:continue
            f=D/source/f'obstructions_{s.i}.json'
            proof=read(f)
            orders=sorted(b['limits'])
            check(proof['orders']==orders and proof['i']==s.i,'orders')
            x=s.e.s
            a=[s.i,len(orders),len(proof['cuts']),*x['depot'],0,21600]
            for k in orders+[v+50 for v in orders]:
                l,h=x['time_windows'][k-1]
                a.extend([*x['loc'][k-1],(l-10)*3600,(h-10)*3600+60*b['limits'].get(k-50,0)])
            a.extend(proof['cuts'])
            t=time.monotonic()
            p=subprocess.run([str(exe)],text=True,input=' '.join(map(str,a)),stdout=subprocess.PIPE,check=True)
            i,size,visits,left=map(int,p.stdout.split())
            check(s.i==i and left==proof['remaining'] and len(proof['cuts'])==size,'two-way')
            stats.append(dict(i=i,n=len(orders),input_sha=sha(f),cuts=size,reverse_nodes=visits,
                           partitions=1<<(len(orders)-1),left=left,seconds=time.monotonic()-t))
            print(stats[-1],flush=True)
            write(out/f'check_{i}.json',stats[-1])
        check(len(stats)==len(targets),'number')
        table(out/'independent.csv',stats)
if __name__=='__main__':main(outdir(sys.argv[1]),sys.argv[2],list(map(int,sys.argv[3:])))
