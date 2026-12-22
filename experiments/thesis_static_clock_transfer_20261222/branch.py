"""Pin down the first nonidentical action. Verify both mask states and enumerate outstanding drop-offs."""
from inputs import *
import state_mcvrptw_v2 as statecode
def part(x,prefix):
    k=prefix[-1]
    assert k!=0
    previous=0
    idx=max([i+1 for i,a in enumerate(prefix) if a==0]+[0])
    seg=[k for k in prefix[idx:] if k<=100]
    tw=x['time_windows'].double().tolist()
    mat=x['road_travel_time_matrix_hours'].double().tolist()
    types=x['node_type'].tolist()
    depart=max(10.,tw[seg[0]-1][0]-mat[0][seg[0]])
    u=depart;v=0;hold={};viols=[]
    def step(t,v,k,hold,stops):
        arr=t+mat[v][k]
        t=max(arr,tw[k-1][0])
        if k<=50:
            stops.append(('pickup',k,(arr-tw[k-1][1])*3600))
            hold[k]=t+.05
        else:
            old=hold.pop(k-50)
            if types[k-1]:
                stops.append(('ride',k,(arr-old-min(70/60,mat[k-50][k]+.5))*3600))
        return t+.05,k
    for k in seg:u,v=step(u,v,k,hold,viols)
    opts=[]
    for seq in itertools.permutations([k+50 for k in hold]):
        on=dict(hold);t,at=u,v
        terms=list(viols)
        for k in seq:t,at=step(t,at,k,on,terms)
        back=t+mat[at][0]
        terms.extend([('shift',0,(back-16)*3600),('duration',0,(back-depart-3)*3600)])
        opts.append(dict(peak=max(z[2] for z in terms),stops=seq,checks=terms))
    return dict(segment=seg,n=len(opts),small=sum(z['peak']<=.036 for z in opts),
        normal=sum(z['peak']<=.36 for z in opts),minimal=max(0.,min(z['peak'] for z in opts)),best=min(opts,key=lambda z:z['peak']))
def trace(x,history,proposals,tol):
    statecode.FEASIBILITY_TOLERANCE=tol
    state=MCVRPPDTW.make_state(select_batch([x],[0]),**STATE_KWARGS)
    for pos,k in enumerate(history):
        m=state.get_mask()
        check(not m[0,0,k],'prefix',pos,k)
        state=state.update(torch.tensor([k]),current_mask=m)
    m=state.get_mask()
    z=state.get_mask(skip_pickup_commitment=True)
    return dict(tol=tol,allowed=[not bool(m[0,0,k]) for k in proposals],relaxed=[not bool(z[0,0,k]) for k in proposals],
        n_open=int(state.get_open_started_count()[0]),at=float(state.current_time.item()))
def run(out):
    details=[]
    for tag,base in [('native512','validation_a'),('map256','mapping_a')]:
        data,_=opening(tag)
        for f in sorted((D/'narrow').glob('*.jsonl')):
            if not (D/base/f.name).exists():continue
            orig={r['i']:r for r in map(json.loads,(D/base/f.name).read_text().splitlines())}
            for v in map(json.loads,f.read_text().splitlines()):
                i=v['i']
                a=orig[i]
                if a['paths']==v['paths']:continue
                step=next(j for j,(l,r) in enumerate(zip(a['act'],v['act'])) if l!=r)
                history=a['act'][:step]
                proposals=[a['act'][step],v['act'][step]]
                x=data[i]
                record=dict(tag=tag,name=f.stem,i=i,step=step,history=history,actions=proposals,
                    masks=[trace(x,history,proposals,tol) for tol in [.0001,.00001]],
                    proposed=[part(x,history+[k]) if 1<=k<=100 else None for k in proposals])
                print(f.stem,i,step,proposals,[r['allowed'] for r in record['masks']],
                    [r['minimal'] if r else None for r in record['proposed']],flush=True)
                details.append(record)
    write(out/'paths.json',details)
if __name__=='__main__':run(fresh(sys.argv[1]))
