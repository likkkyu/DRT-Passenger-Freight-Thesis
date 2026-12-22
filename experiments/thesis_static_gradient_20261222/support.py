from loss_options import *
import collections,hashlib,csv,sys
from pathlib import Path
D=Path(__file__).resolve().parent
P=D.parent/'thesis_static_turnaround_20261222'
def read(name):
    p=P/(name+'.csv')
    h={s.split('  ',1)[1]:s.split('  ',1)[0]for s in (P/'SHA256SUMS').read_text().splitlines()}
    assert hashlib.sha256(p.read_bytes()).hexdigest()==h[name+'.csv']
    with p.open(encoding='utf-8-sig')as f:return [{k:float(x) if x!='' else None for k,x in row.items()}for row in csv.DictReader(f)]
def table(p,rows):
    with p.open('x',encoding='utf-8-sig',newline='')as f:
        w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
def main(out):
    rows=read('clock_a/plans')
    ranks=read('rank_a/ranks')
    ref={(int(r['n']),int(r['i'])):int(r['base']) for r in read('clock_a/references')}
    sets=collections.defaultdict(dict)
    for r,s in zip(rows,ranks,strict=True):
        assert all(r[k]==s[k]for k in ('n','i','k'))
        assert r['peak']>=0 and r['peak2']>=0 and r['energy']>=-1e-7 and r['km']>=-1e-7 and r['timely']>=0
        assert abs(s['score']-r['saved']-r['km']/s['reference_km'])<1.e-9
        sets[int(r['n']),int(r['i'])][int(r['k'])]=dict(r,score=s['score'])
    assert len(sets)==64 and sum(map(len,sets.values()))==7136
    record=[];summary=[]
    for clock in ('neither','original','later','both'):
        for caps in [180,20]:
            for kind in ('saved','count','J','score'):
                for n in [100,200]:
                    buf=[]
                    for i in range(32):
                        g=sets[n,i];base=ref[n,i]
                        assert abs(g[base][kind])<1.e-9
                        a=[x[kind]for x in g.values()if x['max_min']<=caps+1e-7
                           and (clock not in ('original','both')or x['net']<=1e-7)
                           and (clock not in ('later','both')or x['net2']<=1e-7)]
                        # Quantize ties explicitly so floating point noise cannot inflate the illustrative support.
                        vals=[round(x,9)for x in a];cnt=collections.Counter(vals);k=len(vals)
                        assert k>=1 and 0 in cnt and min(a)>-1e-7
                        prob=lambda m:1.-sum((v/k)**m for v in cnt.values())
                        if kind=='score':
                            y=torch.tensor([[-v,0.]for v in vals],dtype=torch.float64)
                            ll=torch.zeros_like(y,requires_grad=True)
                            result=estimate(y,ll,baseline='instance_loo',feasible=torch.ones_like(y,dtype=torch.bool))
                            result.loss.backward()
                            torch.testing.assert_close(ll.grad[:,0],y[:,0]/(2*k))
                            assert result.effective_groups==k-cnt[0]
                        buf.append(dict(n=n,clock=clock,cap=caps,target=kind,i=i,plans=k,unique=len(cnt),
                            better=k-cnt[0],positive=int(len(cnt)>1),p2=prob(2),p4=prob(4),p8=prob(8),
                            pure_plus_one=1-cnt[0]/k,max_gain=max(a)))
                    record.extend(buf)
                    summary.append(dict(n=n,clock=clock,cap=caps,target=kind,plans=sum(z['plans']for z in buf),
                        flexible=sum(z['plans']>1 for z in buf),informative=sum(z['positive']for z in buf),
                        **{f:sum(z[f]for z in buf)/32 for f in ['p2','p4','p8','pure_plus_one']}))
    table(out/'scenarios.csv',record);table(out/'summary.csv',summary)
if __name__=='__main__':
    torch.set_num_threads(1)
    out=D/sys.argv[1];assert out.parent==D;out.mkdir();main(out)
