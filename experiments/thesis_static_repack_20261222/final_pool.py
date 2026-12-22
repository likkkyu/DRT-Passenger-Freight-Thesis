from expanded import *
U=D/'expanded_a';V=D/'final_a'
def data(n,i,stage):
    name=f'{n}_{i:02d}.json'
    a,z=D/f'route{n}'/name,D/f'exact{n}'/name
    if stage!='first':
        if (U/'routes'/name).exists():a=U/'routes'/name
        z=U/name
    if stage=='final'and (V/name).exists():a=V/'routes'/name;z=V/name
    return read(a),read(z)
def close(out):
    rdir=out/'routes';rdir.mkdir()
    assert (D/'tight_a/jobs.csv').exists()
    with build()as exe:
        for n,i,x,b in locked():
            name=f'{n}_{i:02d}.json'
            f=D/'tight_a'/name
            if not f.exists():continue
            jobs=read(f);more=[r for z in jobs for r in z['found']]
            if not more:continue
            before,_=data(n,i,'expanded')
            a=assemble(n,i,x,b,rdir,extra(n,i)+more)
            assert {tuple(z['path'])for z in before['pool']}<={tuple(z['path'])for z in a['pool']}
            q=run(a,exe)
            assert not any(v['partial']for v in q['logs'].values())
            write(out/name,q);g=q['groups']
            print(n,i,len(more),*[g[tag]['trips']for tag in ['pure','original','guard']],flush=True)
if __name__=='__main__':close(fresh())
