"""Sensitivity: hold the original short trip passenger service starts fixed."""
from waits import *
import copy
source=inspect.getsource(flex)
code=source.replace('back-3)', 'back-(3-reserve/60))')
assert source!=code
scope=globals().copy()
exec(code,scope)
text=Path(__file__).with_name('check_waits.py').read_text()
exec(text[text.index('def travel('):text.index('rows=[];neg=[]')])
out,inp,flexdir=map(Path,sys.argv[1:]);out.mkdir()
with (flexdir/'retimed.csv').open(encoding='utf-8-sig')as f:q=list(csv.DictReader(f))
rows=[]
for n in [100,200]:
    xs=load(inp/f'x{n}.json');data=load(inp/f'a{n}.json')
    for v in q:
        if int(v['n'])!=n or v['field']!='pax':continue
        tag={k:int(v[k])for k in ('n','e','i','draw')}
        z,=[z for z in data if all(z[k]==a for k,a in tag.items())]
        trips,_=parse(z);s=xs[z['i']]
        req=set(json.loads(v['required']))
        pool=set(range(1,n+1))-{j for r in trips[:-1] for j in r if j<=n}
        ref=travel(s,trips[-1])[2]
        for mode,locked in [('free',set()),('pickup',req),('both',req|{j+n for j in req})]:
            ss=dict(s,time_windows=copy.deepcopy(s['time_windows']))
            for j in locked:
                assert ss['time_windows'][j-1][0]-1e-10<=ref[j]<=ss['time_windows'][j-1][1]+1e-10
                ss['time_windows'][j-1]=[ref[j],ref[j]]
            for reserve in [0,1,5]:
                scope['reserve']=reserve
                status,steps,proof=scope['flex'](ss,pool,req)
                if proof:
                    r,t=proof
                    assert req<=set(r) and max([0]+[abs(ref[j]-t[r.index(j)])for j in locked])<1e-9
                    assert t[-1]+.05+math.dist(s['loc'][r[-1]-1],s['depot'])*.4<=t[0]+3-reserve/60+1e-9
                rows.append(dict(**tag,mode=mode,reserve=reserve,status=status,steps=steps,proof=json.dumps(proof)))
table(out,'locks',rows)
