from final_pool import *
import replay
def final_data(n,i,stage):
    path=D/'revision_a';name=f'{n}_{i:02d}.json'
    if stage=='final' and (path/name).exists():return read(path/'routes'/name),read(path/name)
    return data(n,i,stage)
def close_four(out):
    work=out/'routes';work.mkdir()
    with build()as exe:
        for n,i,x,b in locked():
            if n!=100 or i not in [12,13]:continue
            name=f'{n}_{i:02d}.json'
            more=[r for z in read(D/'tight_a'/name)for r in z['found']]
            latest=[]
            for j in range(4):
                v=read(D/f'four_a/100_{i:02d}_{j}.json')
                if v['success']:latest.extend(v['paths'])
            if not latest:continue
            prev,q=data(n,i,'final')
            a=assemble(n,i,x,b,work,extra(n,i)+more+latest)
            assert {tuple(z['path'])for z in prev['pool']}<={tuple(z['path'])for z in a['pool']}
            q=run(a,exe)
            assert not any(v['partial']for v in q['logs'].values())
            write(out/name,q)
            print(name,[v['trips']for v in q['groups'].values()])
if __name__=='__main__':
    close_four(fresh())
    replay.data=final_data
    out=D/sys.argv[2];assert out.parent==D;out.mkdir()
    replay.verify(out)
