"""Teacher-force GA/SA actions through the current frozen DRL State and admission test."""
from gap_check import DEST, OUT, table
from protocol import config,dataset,read,record_path,verify_inputs,sha,validate,write
from worker import tensors
from collections import Counter


def walk(drl,row,rec,kw):
    drl.lazy.clear()
    for k in drl.STATS:
        drl.STATS[k]=0
    inp=drl.default_collate([tensors(row['sample'])])
    state=drl.MCVRPPDTW.make_state(inp,**kw)
    result=dict(i=row['i'],method=rec['method'],r=rec['repeat'],served=rec['audit']['total'],
                status='pass',step=0,node=-1,search_delta=0,plan=rec['audit']['plan_sha'])
    for j,node in enumerate(rec['actions']):
        mask=state.get_mask().clone()
        prior=drl.lazy.STATS['search_nodes']
        if mask[0,0,node]:
            result.update(status='base_mask',step=j+1,node=node)
            return result
        if not state._hard4_certify_one(0,node,mask):
            result.update(status='uncertified',step=j+1,node=node,
                          search_delta=drl.lazy.STATS['search_nodes']-prior)
            return result
        if node in (0,state.reject_index):
            mask=state._hard4_materialize_full(mask,[0])
        state=state.update(drl.torch.tensor([node]),current_mask=mask)
    assert state.all_finished()
    return result


def main():
    import decoder as drl
    n=25
    ix=verify_inputs()
    assert read(DEST/'manifest.json')['archive']==ix
    p=config(n)['profile']
    drl.ac.Config.set_normalization_profile(n,p)
    kw=config(n)['kwargs']
    run=sha(DEST/'manifest.json')
    data=dataset(n)
    rows=[]
    todo=[(i,m,0) for i in range(200) for m in ('GA','SA')]
    # The roundoff case is a separate check, not part of the 400-route cohort.
    todo.append((191,'GA',3))
    with drl.torch.no_grad():
        for i,m,r in todo:
            rec=read(record_path(DEST,n,i,m,r))
            validate(rec,data[i],m,r,p,run)
            test=walk(drl,data[i],rec,kw)
            rows.append(test)
            if len(rows)%50==0:
                print(len(rows),Counter(x['status'] for x in rows),flush=True)
                table('mask_replay_25.csv',rows)
    table('mask_replay_25.csv',rows)
    print(rows[-1])


if __name__=='__main__':
    main()
