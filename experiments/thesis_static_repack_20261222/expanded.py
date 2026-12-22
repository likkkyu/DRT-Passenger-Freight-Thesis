from counter import *
def first(n,name):
    return read(D/f'route{n}'/name),read(D/f'exact{n}'/name)
def extra(n,i):
    name=f'{n}_{i:02d}.json';rr=[]
    for p in [D/'counter_a'/('work_'+name),D/'ceiling_a'/name]:
        if p.exists():
            for z in read(p):rr.extend(z['found'])
    for tag in ('escape_a','long_a'):
        for f in sorted((D/tag).glob(name[:-5]+'_*.json')):
            z=read(f)
            if z['success']:rr.extend(z['paths'])
    return rr
def main(out):
    rdir=out/'routes';rdir.mkdir()
    meta=[]
    for folder in ['counter_a','ceiling_a','escape_a','long_a']:assert (D/folder/'jobs.csv').exists()
    with build()as exe:
        for n,i,x,b in locked():
            name=f'{n}_{i:02d}.json'
            a,q=first(n,name);bonus=extra(n,i)
            if bonus:
                z=assemble(n,i,x,b,rdir,bonus)
                assert {tuple(r['path'])for r in a['pool']}<={tuple(r['path'])for r in z['pool']}
                q=run(z,exe)
                assert not any(v['partial']for v in q['logs'].values()),name
            else:z=a
            write(out/name,q)
            g=q['groups']
            meta.append(dict(n=n,i=i,routes=len(a['pool']),added=len(z['pool'])-len(a['pool']),source='expanded'if bonus else 'first',
                    pure=g['pure']['trips'],guard=g['guard']['trips'],initial=g['initial']['trips'],original=g['original']['trips']))
            if bonus or g['pure']['trips']>g['guard']['trips']:
                print(n,i,len(bonus),g['pure']['trips'],g['original']['trips'],g['guard']['trips'],flush=True)
    table(out/'changes.csv',meta)
if __name__=='__main__':main(fresh())
