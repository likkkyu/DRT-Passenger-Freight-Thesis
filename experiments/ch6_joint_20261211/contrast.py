"""Compare the paired advantage under different traffic conditions."""
from pathlib import Path
import numpy as np,csv,json,sys
out=Path(__file__).resolve().parent
if len(sys.argv)>1:out=out/'interim'
rows=list(csv.DictReader(open(out/'runs.csv')))
def arm(cv,name,k):
 return np.array([float(r[k]) for r in rows if r['arm']==name and int(r['cv'])==cv]).reshape(32,-1)
rng=np.random.default_rng(261211)
ix=rng.integers(32,size=(10000,32,1));it=rng.integers(30,size=(10000,32,30));id0=rng.integers(5,size=(10000,32,5))
res={}
for k in ['dyn','allOK','dynF','dynOK']:
 z=[arm(c,'D2-SP-5',k)-arm(c,'D1-SP-5',k) for c in [0,10,20]]
 for j in [0,1]:
    v=z[2][ix,it].mean((1,2))-z[j][ix,it if j else id0].mean((1,2))
    res[k+str(j)]=[z[2].mean()-z[j].mean(),*np.percentile(v,[2.5,97.5])]
print(res)
(out/'contrast.json').write_text(json.dumps(res,indent=2))
