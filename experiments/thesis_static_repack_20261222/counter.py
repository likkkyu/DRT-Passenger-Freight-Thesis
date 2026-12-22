from exact import *
from routes import assemble,inp
def check(out):
    log=[]
    with compiler(out)as exe,build()as cover:
        for n,i,x,b in locked():
            name=f'{n}_{i:02d}.json'
            q=read(D/f'exact{n}'/name)
            assert not any(v['partial']for v in q['logs'].values())
            v=q['groups'];k=v['pure']['trips']
            if min(v['original']['trips'],v['guard']['trips'])>=k:continue
            first=read(D/f'route{n}'/name)
            base=[first['pool'][idx]['path']for idx in v['pure']['idx']]
            bonus=[];work=[]
            for j,seedroutes in enumerate([b['extra'],base]):
                r=solve(exe,n,261222300+1000*n+10*i+j,k-1,450,inp(n,x,b),seedroutes)
                bonus.extend(r['found']);work.append(r)
                log.append(dict(n=n,i=i,j=j,**{a:z for a,z in r.items()if a not in ('paths','found')}))
            write(out/('work_'+name),work)
            if bonus:
                a=assemble(n,i,x,b,out,bonus)
                ans=run(a,cover)
                assert not any(v['partial']for v in ans['logs'].values())
            else:ans=q
            write(out/('final_'+name),ans)
            print(n,i,k,[r['when']for r in work],*[ans['groups'][tag]['trips']for tag in ['pure','original','guard']],flush=True)
    table(out/'jobs.csv',log)
if __name__=='__main__':check(fresh())
