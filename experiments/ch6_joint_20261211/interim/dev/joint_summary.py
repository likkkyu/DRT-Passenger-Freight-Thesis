import csv,numpy as np,json
from pathlib import Path
out=Path(__file__).resolve().parent/'interim'
rows=list(csv.DictReader(open(out/'runs.csv')))
names=['D1-SP','D2-SP','D1-SP-5','D2-SP-5']
rates={'allOKrate':('allOK','cargo'),'onTime':('joint','accepted'),'over5rate':('over5','pax'),'over10rate':('over10','pax'),'rideRate':('ride','pax'),'ride5rate':('ride5','pax'),'longRate':('long','trip'),'lateRate':('late','trip'),'msRate':('over50','epochs'),'tightRate':('startRisk','tight'),'upmean':('upshift','pax')}
summary={};diff={};mat={}
def measure(x,key):
 if key in rates:
    a,b=rates[key]
    return x[a].sum()/x[b].sum()*(1 if key=='upmean' else 100)
 return x[key].mean()
for cv,m in [(0,5),(10,30),(20,30)]:
 rng=np.random.default_rng(261211)
 ix=rng.integers(32,size=(10000,32,1));jx=rng.integers(m,size=(10000,32,m))
 w=np.zeros((10000,32*m),dtype=np.float64)
 np.add.at(w,(np.arange(10000)[:,None,None],ix*m+jx),1)
 for name in names+(['R5','R10','R20'] if False else []):
    rec=[r for r in rows if int(r['cv'])==cv and r['arm']==name]
    assert [(int(r['scene']),int(r['rep'])) for r in rec]==[(i,j) for i in range(32) for j in range(m)]
    x={key:np.array([float(r[key]) for r in rec]) for key in rec[0] if key not in ['arm','scene','rep','cv']}
    x['oldOK']=x['allOK']-x['dynOK'];x['dynP']=x['dyn']-x['dynF']
    x['looseLong']=x['long']-x['startRisk'];rates['looseRate']=('looseLong','loose')
    assert np.all(x['avoided']-x['emerged']==x['activeCargoLong']-x['removedLong']) or cv==0
    assert np.all(x['caseNom']+x['caseEarly']+x['caseLast']==x['long'])
    mat[cv,name]=x
    summary[str(cv)+name]={key:measure(x,key) for key in [*x,*rates]}
    summary[str(cv)+name]['totals']={key:float(v.sum()) for key,v in x.items()}
 def compare(a,b,key):
    if key in rates:
        num,den=rates[key]
        return (a[num]/a[den]-b[num]/b[den])*(1 if key=='upmean' else 100)
    return (a[key]-b[key])/(32*m)
 boot={}
 for name in names+(['R5','R10','R20'] if False else []):
    x=mat[cv,name]
    keys=list(x)
    boot[name]=dict(zip(keys,(redacted@example.org(list(x.values()),axis=1)).T))
 for l,r in [(names[0],names[1]),(names[2],names[3]),(names[0],names[2]),(names[1],names[3])]+([(names[3],q) for q in ['R5','R10','R20']] if False else []):
    a,b=mat[cv,r],mat[cv,l];z={}
    for key in ['dyn','dynP','dynF','dynOK','allOK','oldOK','cargoDone','joint','onTime','over5rate','rideRate','longRate','lateRate','km','activeF','allOKrate','upmean','active','over10rate']:
        est=measure(a,key)-measure(b,key)
        vals=compare(boot[r],boot[l],key)
        z[key]=[est,*np.percentile(vals,[2.5,97.5])]
        if key=='allOK':
            direction=np.sign((a[key]-b[key]).reshape(32,m).sum(1))
            z['sign']=[int(sum(direction==v)) for v in [1,0,-1]]
    diff[str(cv)+l+'>'+r]=z
 if False:
    for name in names+['R5','R10','R20']:
        x=mat[cv,name];z=boot[name]
        diff['omit'+name]=[100*(x['avoided']-x['emerged']).sum()/x['activeCargo'].sum(),*np.percentile(100*(z['avoided']-z['emerged'])/z['activeCargo'],[2.5,97.5])]
for f,v in [('means',summary),('paired',diff)]:
 (out/(f+'.json')).write_text(json.dumps(v,indent=2,allow_nan=False))
