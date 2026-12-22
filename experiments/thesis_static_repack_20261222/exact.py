from select20 import *
@contextmanager
def build():
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'cover'
        subprocess.run(['clang++','-std=c++17','-O3','-Wall','-Wextra','-Werror','-pedantic',str(D/'cover.cpp'),'-o',str(exe)],check=True)
        yield exe
def run(a,exe,budget=20000000):
    init=assess(a,range(a['initial']));idx={k:i for i,k in enumerate(sorted(init['late']))}
    seq=[len(idx),max(v['host']for v in a['pool'])+1,len(a['pool']),a['initial'],budget]
    for v in a['pool']:
        seq.extend([v['host'],v['km'],v['energy'],v['dep'],v['ret'],len(v['ids'])])
        l={int(k):v for k,v in v['late'].items()}
        for k in v['ids']:seq.extend([idx[k],l[k]])
    t=time.monotonic()
    raw=subprocess.run([str(exe)],input=' '.join(map(str,seq))+'\n',text=True,capture_output=True)
    assert raw.returncode==0,raw.stderr
    elapsed=time.monotonic()-t
    groups={'initial':init};logs={}
    for key,line in zip(['pure','original','guard'],raw.stdout.splitlines(),strict=True):
        v=iter(map(int,line.split()))
        logs[key]=dict(nodes=next(v),feasible=next(v),partial=next(v))
        cap=groups['pure']if key=='guard'else init
        for tag in (key,key+'_load',key+'_flex'):
            ids=[next(v)for j in range(next(v))]
            r=assess(a,ids)
            assert valid(r,cap,not tag.endswith('_flex')) and (key!='pure'or not r['moved'])
            groups[tag]=r
        assert next(v,None)is None
    return dict(n=a['n'],i=a['i'],id=a['id'],elapsed=elapsed,groups=groups,logs=logs,budget=budget)
def main(out,dirs,start=0,stop=64):
    with build()as exe:
        for path in dirs:
            for f in sorted((D/path).glob('???_??.json')):
                q=int(f.stem[-2:])+32*(f.name.startswith('200'))
                if not start<=q<stop:continue
                obj=run(read(f),exe);g=obj['groups'];z=obj['logs']
                write(out/f.name,obj)
                print(f.stem,*(g[k]['trips']for k in ['initial','pure','original','guard']),round(obj['elapsed'],2),
                      sum(v['nodes']for v in z.values()),sum(v['partial']for v in z.values()),flush=True)
if __name__=='__main__':main(fresh(),sys.argv[2:])
