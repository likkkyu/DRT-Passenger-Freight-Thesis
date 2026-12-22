"""Plan feasibility with original vehicle IDs and transfer attribution on surviving routes."""
from check_supply import schedules,EPS
import json,csv
from pathlib import Path
from collections import Counter
H=Path(__file__).parent
data=schedules()
changes={}
trouble=[]
reassigned=unassigned=0
for i in sorted({i for i,f in data}):
    _,_,_,orig,dep,ret,first,_,prev,unit,_,_,ids=data[i,True]
    _,_,_,alt,ds,es,target,_,pred,uid,_,_,js=data[i,False]
    k,=set(ids)-set(js)
    affected={v for v in orig[k] if v<=50}
    assert set(first)-set(target)<=affected
    unassigned+=len(set(first)-set(target))
    pool={}
    for j in sorted(range(len(js)),key=lambda j:(ds[j],j)):
        u=js[j]
        change={v for v in alt[j] if v<=50 and v not in orig[u]}
        assert change<=affected
        reassigned+=len(change)
        changes[i,u]=sorted(change)
        car=unit[u]
        if car in pool:
            q=pool[car]
            if es[q]+5>ds[j]+EPS:trouble.append((i,car,js[q],u,es[q]+5-ds[j]))
        pool[car]=j
print('unassigned / reassigned',unassigned,reassigned)
print('cannot keep original IDs (scene,vehicle,preceding,following,excess minutes)',trouble)
assert (unassigned,reassigned,len(trouble))==(143,14,5)
assert len({x[0]for x in trouble})==5
print('transferred to retained (scene,trip) 17/4, 45/2',changes[17,4],changes[45,2])
assert len(changes[17,4])==1 and len(changes[45,2])==2
with (H/'flows.csv').open(encoding='utf-8-sig')as f:
    delivered=Counter((int(v['scene']),int(v['trip']))for v in csv.DictReader(f)if v['group']=='full_retained')
print('B-only retained legs',delivered)
assert delivered=={(17,4):24,(45,2):43}
