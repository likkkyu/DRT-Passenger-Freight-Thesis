"""Single-case probes of a known dead end. Leave other rows in the historical batch unchanged."""
from legacy import *
import legacy
from audit import verify,dataset
from insertions import plan
def main(out):
    folder,_=init('a00180e',out)
    m,kw,h=model(200,7)
    x=dataset(200)
    data=legacy.ds(num_samples=3,graph_size=200,seed=1234)
    seq=read(D/'goods_b/combined.json')['actions'][:9]
    assert seq[3]==173
    branches={'one_167':{3:167},'one_173':{3:173},'trip_173':{j:t for j,t in enumerate(seq) if j>=3}}
    rows=[]
    for name,spec in branches.items():
        old=legacy.AM._select_node
        idx=0;override=[]
        def pick(self,probs,mask):
            nonlocal idx
            u=old(self,probs,mask).clone()
            if idx in spec:
                k=spec[idx]
                check(not mask[0,k] and probs[0,k]>0,'illegal',idx,k)
                override.append(dict(t=idx,old=int(u[0]),choice=k,p=float(probs[0,k])))
                u[0]=k
            idx+=1
            return u
        legacy.AM._select_node=pick
        try:result=trace(m,kw,list(data),False)
        finally:legacy.AM._select_node=old
        save(out/(name+'.json'),dict(steps=override,trace=result))
        for i,r in enumerate(result):
            orig=plan(200,7,i)
            check(orig['sha']==r['sha'] and orig['hist'][:3]==r['hist'][:3],'prefix')
            if i:check(r['hist']==orig['hist'],'control row')
            measure,paths=verify(r,x[i],200)
            if i==0:
                rows.append(dict(name=name,changed=sum(q['old']!=q['choice'] for q in override),
                    same_first_trip=int(paths[0]==seq[:-1]),**measure))
                print(rows[-1],flush=True)
    table(out/'summary.csv',rows)
if __name__=='__main__':main(fresh(sys.argv[1]))
