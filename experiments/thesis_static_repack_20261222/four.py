from generate import *
BASE=E/'thesis_static_free_dispatch_20261222/relax.cpp'
def main(out):
    assert manifest(BASE.parent)[BASE.name]==sha(BASE)
    s=BASE.read_text()
    s=s.replace('[101]','[201]').replace('i<=100','i<=200').replace('j<2;', 'j<4;').replace('cand(2)','cand(4)')
    s=re.sub(r'\b50\b','100',s).replace('1e-9','1e-10')
    assert 'j<4;' in s and 'cand(4)'in s
    f=out/'four.cpp';f.write_text(s)
    log=[]
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'relax'
        subprocess.run(['clang++','-std=c++17','-O3','-Wall','-Wextra','-Werror',str(f),'-o',str(exe)],check=True)
        for n,i,x,b in locked():
            if n!=100 or i not in [12,13]:continue
            ids=sorted(k for r in b['extra']for k in r if k<=n);data=inp(n,x,b)
            for j in range(4):
                seed=261222900+10*i+j
                t=time.monotonic()
                raw=subprocess.run([str(exe)],text=True,input=' '.join(map(str,[seed,len(ids),4800,1,*ids,*data]))+'\n',capture_output=True,check=True)
                z=iter(raw.stdout.split())
                err=float(next(z));calls=int(next(z));it=int(next(z));routes=[[int(next(z))for _ in range(int(next(z)))]for j in range(4)]
                assert next(z,None)is None and sorted(k for r in routes for k in r if k<=n)==ids
                meta=dict(n=n,i=i,j=j,seed=seed,violation=err,calls=calls,first=it,secs=time.monotonic()-t,success=int(err<=1e-10))
                log.append(meta)
                write(out/f'{n}_{i:02d}_{j}.json',dict(**meta,paths=routes))
                print(i,j,it,err,round(meta['secs'],1),flush=True)
    table(out/'jobs.csv',log)
if __name__=='__main__':main(fresh())
