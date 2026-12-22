"""Isolate the 2 clock changes, leaving energy accounting and the penalty weight as in July."""
from pathlib import Path
import sys,inspect,textwrap
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P.parent/'thesis_static_gradient_20261222'))
from lineage import *
from directions import moments,historical
out=P/sys.argv[1];out.mkdir()
inp=P/sys.argv[2]
ar,_=legacy.init(VERSION,out)
M=legacy.Problem;before=M._compute_time_and_delay
source=textwrap.dedent(inspect.getsource(before)).replace('@staticmethod\n','')
old='current_time = torch.where(leaving_depot, dispatch_time, current_time)'
assert source.count(old)==1
ns={};exec(source.replace(old,old.replace('dispatch_time,','dispatch_time + depart_travel,')),before.__globals__,ns)
after=ns['_compute_time_and_delay']
rows=[];dirs=[]
for n in (100,200):
    xs=read(inp/f'x{n}.json');data=read(inp/f'a{n}.json')
    batch={k:torch.tensor([xs[z['i']][k]for z in data],dtype=torch.float32)for k in xs[0]}
    batch['n_orders']=n
    legacy.config.set_normalization_profile(n,data[0]['p'])
    a=torch.nn.utils.rnn.pad_sequence([torch.tensor(v['actions'])for v in data],batch_first=True)
    dt=[]
    for tag,clock,init in [('old',before,False),('leg',after,False),('depot',before,True),('both',after,True)]:
        M._compute_time_and_delay=staticmethod(clock)
        c,d=M.get_costs(batch,torch.cat([a.new_zeros(len(a),1),a],dim=1)if init else a,return_details=True)
        dt.append((tag,c,d))
    by={}
    for j,z in enumerate(data):
        row={k:z[k]for k in ('n','e','i','draw')}
        row['physical_max']=float(z['prior']['trip_minutes'])
        for tag,c,d in dt:
            for key,k in [('km','total_distance'),('ot','trip_overtime_penalty'),('delay','cargo_delay_cost_raw'),('energy','energy_cost_raw')]:
                row[tag+'_'+key]=float(d[k][j])
            row[tag+'_J']=float(c[j])
        assert abs(row['old_J']-float(z['prior']['old']))<.02
        assert abs(row['old_ot']-float(z['prior']['observed_penalty']))<.002
        rows.append(row);by[z['e'],z['i'],z['draw']]=row
    for e in sorted({v['e']for v in data}):
        for b in range(6):
            obj=read(HERE/f'check{n}/e{e}_{b}.json')
            for draw in range(2):
                s=slice(draw*3,draw*3+3)
                def g(t):return historical(np.array([by[e,3*b+h,draw][t+'_J']for h in range(3)]))
                dirs.append(dict(n=n,e=e,b=b,draw=draw,**moments(np.array(obj['gram'])[s,s],g('old'),g('both'))))
table(out/'effects.csv',rows);table(out/'grad.csv',dirs)
