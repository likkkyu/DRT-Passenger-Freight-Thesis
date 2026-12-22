from counter import *
def main(out):
    prev={(r['n'],r['i']):r for r in read(A/'efficient_a/choices.json')}
    log=[]
    with compiler(out)as exe:
        for n,i,x,b in locked():
            key=f'{n}_{i:02d}.json';g=read(D/f'exact{n}'/key)['groups']
            init=b['extra'];K=len(init)
            if g['original']['trips']>K-2:continue
            res=[]
            for d in range(3,K):
                ok=False
                for tag,rr in [('pure',init),('share',prev[n,i]['left'])]:
                    z=solve(exe,n,261222400+1000*n+10*i+d,K-d,225,inp(n,x,b),rr)
                    ok=ok or bool(z['found'])
                    res.append(dict(arm=tag,d=d,**z))
                    log.append(dict(n=n,i=i,d=d,arm=tag,**{k:v for k,v in z.items()if k not in ('paths','found')}))
                if not ok:break
            write(out/key,res)
            print(n,i,K,[v['when']for v in res],flush=True)
    table(out/'jobs.csv',log)
if __name__=='__main__':main(fresh())
