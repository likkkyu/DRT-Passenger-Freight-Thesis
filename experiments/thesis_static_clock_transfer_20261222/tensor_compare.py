"""Checkpoint serialization includes different metadata. Compare every model tensor directly."""
from decode import *
def run(out):
    verify_files()
    tab=[]
    for x in rows(D/'validation_a/summary.csv'):
        if x['role']!='best':continue
        (m1,e1,h1),(m2,e2,h2)=[load_model(x['run'],k) for k in ('best','last')]
        a,b=m1.state_dict(),m2.state_dict()
        check(a.keys()==b.keys(),'keys')
        diff=sum(not torch.equal(a[k],b[k]) for k in a)
        check((e1==e2)==(diff==0),'epoch')
        tab.append(dict(seed=x['seed'],best=e1,last=e2,tensors=len(a),unequal=diff,h1=h1,h2=h2))
        print(x['seed'],e1,e2,len(a),diff)
    table(out/'tensors.csv',tab)
if __name__=='__main__':run(fresh(sys.argv[1]))
