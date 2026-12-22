from choose import *
import choose
def collect(out):
    raw=(HERE/'turn.cpp').read_text()
    old='        if(a.peak>limit.peak)return;'
    assert raw.count(old)==1
    raw=raw.replace(old,old+'\n        for(int k:a.paths)cerr<<k<<" ";\n        cerr<<"\\n";')
    (out/'complete.cpp').write_text(raw)
    with tempfile.TemporaryDirectory()as td:
        exe=Path(td)/'complete'
        subprocess.run(['clang++','-std=c++17','-O3','-Wall','-Wextra','-Werror','-pedantic',str(out/'complete.cpp'),'-o',str(exe)],check=True)
        original=subprocess.run
        def invoke(*args,**kw):
            z=original(*args,**kw)
            if z.returncode!=0:raise RuntimeError(z.stderr[-500:])
            paths.extend([list(map(int,row.split()))for row in z.stderr.splitlines()])
            return z
        ref={(v['n'],v['i'],v['index']):v['idx']for v in read(HERE/'compare_a/selected.json')}
        import csv
        with open(HERE/'compare_a/scores.csv',encoding='utf-8-sig')as f:
            values=list(csv.DictReader(f))
        data=[]
        try:
            choose.subprocess.run=invoke
            for n,i,x,b,a,q in cases():
                enrich(a,b,n,i);paths=[]
                info,plans=solve(a,q['groups']['pure'],list(range(len(a['pool']))),exe)
                assert len(paths)==len(set(map(tuple,paths))) and len(paths)>0
                subset=[v for v in values if (int(v['n']),int(v['i']))==(n,i)]
                assert len(subset)==len(plans)==170
                for p,v in zip(plans,subset):
                    assert (p[0],p[1],p[2],str(p[3]))==(v['mode'],int(v['guard']),v['pref'],v['cap'])
                    assert list(p[4])==ref[n,i,int(v['index'])],(n,i,p)
                data.append(dict(n=n,i=i,kept=len(paths),**info))
                write(out/f'{n}_{i:02d}.json',dict(id=a['id'],ids=paths))
                if i%8==0 or i in [11,31]:print(n,i,len(paths),info['nodes'],round(info['seconds'],2),flush=True)
        finally:choose.subprocess.run=original
    table(out/'trace.csv',data)
if __name__=='__main__':collect(fresh())
