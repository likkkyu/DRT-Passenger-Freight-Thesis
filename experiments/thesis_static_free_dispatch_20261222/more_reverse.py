from reverse import *
def run(out,source,ids):
    stats=[]
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'verify'
        f=exe.with_suffix('.cpp')
        mainpart='int main(){'+(OLD/'independent.cpp').read_text().split('int main(){')[1]
        mainpart=mainpart.replace('if(possible(a<<N','instance++;if(possible(a<<N')
        f.write_text(generate().split('int main(){')[0]+mainpart)
        compile_cpp(f,exe)
        for s,b,g,p,t in dataset():
            if s.i not in ids:continue
            file=HERE/source/f'obstructions_{s.i}.json'
            proof=read(file)
            orders=sorted(t)
            check(not any(t.values()) and proof['orders']==orders and proof['i']==s.i,'orders')
            x=s.e.s
            a=[s.i,len(orders),len(proof['cuts']),*x['depot'],0,21600]
            for k in orders+[v+50 for v in orders]:
                l,h=x['time_windows'][k-1]
                a.extend([*x['loc'][k-1],(l-10)*3600,(h-10)*3600])
            a.extend(proof['cuts'])
            t0=time.monotonic()
            v=subprocess.run([str(exe)],text=True,input=' '.join(map(str,a)),capture_output=True,check=True)
            i,size,visits,left=map(int,v.stdout.split())
            check(s.i==i and left==proof['remaining'] and len(proof['cuts'])==size,'two-way')
            stats.append(dict(i=i,n=len(orders),input_sha=sha(file),cuts=size,reverse_nodes=visits,
                           partitions=1<<(len(orders)-1),left=left,seconds=time.monotonic()-t0))
            print(stats[-1],flush=True)
            write(out/f'check_{i}.json',stats[-1])
        check(len(stats)==len(ids),'number')
        table(out/'independent.csv',stats)
if __name__=='__main__':run(fresh(sys.argv[1]),sys.argv[2],list(map(int,sys.argv[3:])))
