from flex_probe import *
def generate():
    h=(OLD/'independent.cpp').read_text().split('int main(){')[0]
    h=h.replace('bool possible(','''struct Slot{U key;int serial;double t,d,b;};
int instance;
Slot cache[1<<18];
bool possible(''')
    h=h.replace('    U avail=hold;', '''    U key=((pending|hold)<<6)+last;
    auto &slot=cache[(key*14029467366897019727ull)>>(64-18)];
    if(slot.serial==instance&&slot.key==key&&slot.t>=latest&&slot.d<=lengths&&slot.b<=earliestEnd)return false;
    slot={key,instance,latest,lengths,earliestEnd};
    U avail=hold;''')
    return h+(HERE/'reverse_tail.cpp').read_text()
def main(out,budget,ids):
    cases={s.i:(s,b) for s,b,*_ in dataset() if s.i in ids}
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'reverse'
        f=exe.with_suffix('.cpp')
        f.write_text(generate())
        compile_cpp(f,exe)
        for i in ids:
            s,b=cases[i]
            ob=OLD/'proof_d'/f'obstructions_{i}.json'
            proof=read(ob)
            orders=sorted(b['limits'])
            check(proof['orders']==orders and proof['i']==i,'orders')
            x=s.e.s
            a=[s.i,len(orders),len(proof['cuts']),budget,*x['depot'],0,21600]
            for k in orders+[v+50 for v in orders]:
                l,h=x['time_windows'][k-1]
                a.extend([*x['loc'][k-1],(l-10)*3600,(h-10)*3600+60*b['limits'].get(k-50,0)])
            a.extend(proof['cuts'])
            t=time.monotonic()
            r=subprocess.run([str(exe)],text=True,input=' '.join(map(str,a)),capture_output=True,check=True)
            tag,left,done,work,n,*opts=map(int,r.stdout.split())
            check(tag==i and left==proof['remaining'] and n==len(opts),'reply')
            row=dict(i=i,sha=sha(ob),left=left,done=done,nodes=work,budget=budget,possible=n,seconds=time.monotonic()-t)
            write(out/f'res_{i}.json',dict(**row,masks=opts,src=sha(f)))
            print(row,flush=True)
            rows.append(row)
        table(out/'reverse.csv',rows)
if __name__=='__main__':main(fresh(sys.argv[1]),int(sys.argv[2]),list(map(int,sys.argv[3:])))
