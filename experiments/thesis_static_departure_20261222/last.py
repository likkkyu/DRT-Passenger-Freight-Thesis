"""Independent LP check on the remaining necessary-condition survivor."""
from run import *
from scipy.optimize import linprog
import itertools,numpy as np
code=Path(__file__).with_name("check_waits.py").read_text()
block=code[code.index('perm=np.'):code.index('def travel(')]
exec(block.replace('alive+=int(good.sum())','survivors.extend(R[good].tolist());alive+=int(good.sum())'))
out,inp=map(Path,sys.argv[1:]);out.mkdir()
rows=[]
for z in load(inp/'a100.json'):
    if z['e']!=10 or z['draw']!=1 or z['i']not in [7,8,10]:continue
    s=load(inp/'x100.json')[z['i']];trips,_=parse(z)
    pool=set(range(1,101))-{j for r in trips[:-1] for j in r if j<=100}
    survivors=[]
    total,alive=bound(s,pool,{trips[-1][0]})
    for seq in survivors:
        r=[0]+seq;xy=[s['depot']]+s['loc']
        dist=lambda a,b:math.dist(xy[a],xy[b])*.4
        M=np.eye(9);A=[];B=[];windows=[(10.,16.)]
        for j,v in enumerate(r[1:],1):
            l,h=s['time_windows'][v-1];pax=s['node_type'][v-1]
            windows.append((l,h if v<=100 or pax else 16.))
            A.append(M[j-1]-M[j]);B.append(-dist(r[j-1],v)-(.05 if j>1 else 0.))
            if v>100 and pax:
                A.append(M[j]-M[r.index(v-100)])
                B.append(min(70/60,.5+dist(v-100,v))+.05)
        A.extend([M[8],M[8]-M[0]])
        B.extend([h-.05-dist(r[-1],0) for h in [16.,3.]])
        check_lp=linprog(np.zeros(9),A_ub=A,b_ub=B,bounds=windows,method='highs',options={'threads':1})
        assert check_lp.status==2,check_lp.message
    rows.append(dict(i=z['i'],total=total,remaining=alive,survivors=json.dumps(survivors),LP_infeasible=len(survivors)))
table(out,'extra',rows)
