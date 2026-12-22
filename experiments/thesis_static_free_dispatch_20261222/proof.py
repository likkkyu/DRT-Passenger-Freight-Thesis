from flex_probe import *
def payload(s,b,budget,ob):
    orders=sorted(b['limits'])
    check(orders==ob['orders'] and ob['i']==s.i,'same index')
    nd=[0]+orders+[v+50 for v in orders]
    x=s.e.s
    check(max(round(20*x['demand_cargo'][o-1]) for o in orders)<=3,'weight')
    a=[s.i,len(orders),budget,0,360001]
    for k in nd[1:]:
        l,h=x['time_windows'][k-1]
        a.extend([math.floor((60*l-600)*1000)-1,math.ceil((60*h-600+b['limits'].get(k-50,0))*1000)+1])
    a.extend(max(0,math.floor(2400*s.e.distance[v][w])-1) for v in nd for w in nd)
    a.extend([len(ob['cuts']),*ob['cuts']])
    return ' '.join(map(str,a))+'\n'
def main(out,budget,ids):
    items={s.i:(s,b) for s,b,*_ in dataset() if s.i in ids}
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        (d/'oracle.hpp').write_text((OLD/'next.cpp').read_text().split('int main(){')[0])
        (d/'forward.cpp').write_text((HERE/'forward.cpp').read_text())
        exe=d/'run'
        compile_cpp(d/'forward.cpp',exe)
        for i in ids:
            s,b=items[i]
            f=OLD/'proof_d'/f'obstructions_{i}.json'
            ob=read(f)
            a=payload(s,b,budget,ob)
            t=time.monotonic()
            cmd=subprocess.run([str(exe)],text=True,input=a,capture_output=True,check=True)
            tag,left,done,work,n,*opts=map(int,cmd.stdout.split())
            check(tag==i and left==ob['remaining'] and n==len(opts),'reply')
            row=dict(i=i,sha=sha(f),left=left,done=done,nodes=work,budget=budget,maybe=n,seconds=time.monotonic()-t)
            write(out/f'res_{i}.json',dict(**row,masks=opts))
            print(row,flush=True)
            rows.append(row)
        table(out/'forward.csv',rows)
if __name__=='__main__':main(fresh(sys.argv[1]),int(sys.argv[2]),list(map(int,sys.argv[3:])))
