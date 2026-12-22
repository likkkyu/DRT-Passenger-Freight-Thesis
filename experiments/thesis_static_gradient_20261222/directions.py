"""Compute counterfactual policy gradients from fixed actions and the exact per-action likelihood Jacobian Gram."""
from pathlib import Path
import numpy as np
import csv,json,sys,math
D=Path(__file__).resolve().parent
def read(path):return json.loads(path.read_text())
def table(path,rows):
    with path.open('x',encoding='utf-8-sig',newline='')as fp:
        t=csv.DictWriter(fp,list(rows[0]));t.writeheader();t.writerows(rows)
def moments(gram,ref,test):
    norm=lambda v:math.sqrt(max(0,float(v@gram@v)))
    a,b=norm(ref),norm(test)
    u=float(ref@gram@test)
    return dict(norm=b,ratio=b/a if a else None,cos=min(1.,max(-1.,u/(a*b))) if a*b else None,
                projection=u/a**2 if a else None,dist=norm(ref/max(1.,a)-test/max(1.,b)))
def alternatives(d,p,denom):
    v=lambda k:np.array([r[k]for r in d],dtype=float)
    reject=v('reject_penalty');unresolved=v('unfulfilled_penalty');ot=v('trip_overtime_penalty')
    ops=v('weighted_energy_cost')+v('weighted_vehicle_cost')+v('weighted_delay_cost')
    total=v('J')
    assert max(abs(ops+reject+unresolved+ot-total))<.04
    late=2.5*v('normalized_cargo_delay_cost')
    assert np.allclose(late,2.5*v('cargo_delay_cost_raw')/p['cargo_delay_cost_raw'])
    return dict(J=total,reject=reject,unresolved=unresolved,overtime=ot,ops=ops,cargo=late,
        combined=reject+unresolved,unserved=575*(v('unfulfilled_orders')+v('rejected_orders')),
        rate500=total-75*v('rejected_orders'),rate620=total+45*v('rejected_orders'),
        no_ot=total-ot,no_reject=total-reject,no_ops=total-ops,
        recalc=total-late+2.5*v('cargo_delay_cost_raw')/denom)
def historical(cost):
    c=cost.astype(np.float32)
    return ((c-np.mean(c))/np.float32(len(c))).astype(float)
def main(out,sizes):
    cases=[];component=[];baseline=[];checks=[];single=[];summary=[]
    for n in sizes:
        home=D/f'check{n}';assert (home/'done.json').exists()
        newp=read(D.parent/f'thesis_static_legacy_stop_20261222/cal{n}/report.json')['computed']['cargo_delay_cost_raw']
        for e in ([10,9]if n==100 else [6,7]):
            info=read(home/f'info{e}.json');p=info['profile']
            for b in range(7):
                z=read(home/f'e{e}_{b}.json');gram=np.array(z['gram'],float)
                assert (z['n'],z['e'],z['b'])==(n,e,b)
                meta=dict(n=n,e=e,b=b)
                L=len(z['rolls'][0]['records'])
                assert len(gram)==(6 if b<6 else 1)and np.min(np.linalg.eigvalsh(gram))>=-1.e-6
                coef=[]
                for j,r in enumerate(z['rolls']):
                    assert r['seed']==261222600+b*10+j
                    vals=alternatives(r['records'],p,newp)
                    if L==1:
                        assert r['norm']==r['loss']==0
                        single.append(dict(**meta,loss=r['loss'],norm=r['norm'],J=r['records'][0]['J'],logp_grad=math.sqrt(gram[0,0]),step=info['steps'][0]))
                        continue
                    tags=dict(**meta,draw=j)
                    ref=historical(vals['J']);coef.append(ref)
                    H=gram[j*L:(j+1)*L,j*L:(j+1)*L]
                    implied=math.sqrt(float(ref@H@ref))
                    assert abs(implied-r['norm'])<=1.e-4*max(1,r['norm'])
                    assert abs(r['torch_norm']-r['norm'])<=1.e-4*max(1,r['norm'])
                    assert r['clipping_error']<=1.e-4
                    checks.append(dict(**tags,direct=r['norm'],reconstructed=implied,torch=r['torch_norm'],flat=r['fp32_flat'],clip=r['clipped'],vector_error=r['relative']))
                    for label,x in vals.items():
                        component.append(dict(**tags,label=label,**moments(H,ref,historical(x))))
                    for k,rec in enumerate(r['records']):
                        cases.append(dict(**tags,i=b*3+k,coefficient=ref[k],**{k:v for k,v in rec.items()if k!='actions'}))
                if L==1:continue
                c=np.array([[q['J']for q in r['records']] for r in z['rolls']])
                assert [v['id']for v in z['rolls'][0]['records']]==[v['id']for v in z['rolls'][1]['records']]
                # Same six trajectories. Average the two independent 3-case estimates BEFORE applying clipping.
                ref=np.concatenate(coef)/2
                centered=c-c.mean(0,keepdims=True)
                paired=centered.flatten()/6
                matches=moments(gram,ref,paired)
                loo=moments(gram,ref,paired*2)
                assert abs(loo['cos']-matches['cos'])<1.e-9 and abs(loo['ratio']-2*matches['ratio'])<1.e-9
                a0=np.r_[coef[0],[0.]*3];a1=np.r_[[0.]*3,coef[1]]
                between=((c.mean(0)-c.mean())**2).sum()*2
                within=(centered**2).sum()
                baseline.append(dict(**meta,cos_draws=moments(gram,a0,a1)['cos'],cos_paired=matches['cos'],paired_ratio=matches['ratio'],
                    between_fraction=between/(between+within),sign_change=int((paired*ref<0).sum()),identical_sign=int((paired*ref>0).sum()),
                    equal_score=int((paired==0).sum()),cross_equal=int((ref==0).sum()),samples=len(paired)))
            sub=[r for r in component if (r['n'],r['e'])==(n,e)]
            for tag in sorted(set(r['label']for r in sub)):
                w=[r for r in sub if r['label']==tag];assert len(w)==12
                a=[r['cos'] for r in w if r['cos'] is not None]
                summary.append(dict(n=n,e=e,tag=tag,nonzero=len(a),mean_ratio=np.mean([v['ratio']for v in w]),
                    median_ratio=np.median([v['ratio']for v in w]),median_cos=np.median(a)if a else None,min_cos=min(a,default=None),
                    median_clipped_distance=np.median([v['dist']for v in w]),max_clipped_distance=max(v['dist']for v in w)))
    for name,data in [('components',component),('draws',checks),('batches',baseline),('tail',single),('cases',cases),('summary',summary)]:
        table(out/(name+'.csv'),data)
    print(len(component),len(checks),len(cases),len(single),max(v['vector_error'] for v in checks))
if __name__=='__main__':
    q=D/sys.argv[1];assert q.parent==D;q.mkdir();main(q,list(map(int,sys.argv[2:])))
