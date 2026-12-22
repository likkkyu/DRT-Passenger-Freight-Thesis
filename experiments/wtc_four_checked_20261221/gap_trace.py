"""Trace the frozen N25 policy without changing any choices or official records."""
from collections import Counter
from worker import tensors
from protocol import (ROOT, HERE, config, dataset, read, record_path, sha, validate,
                      verify_inputs, write)

DEST = ROOT/'outputs/wtc_four_checked_20261221/formal'
OUT = DEST.parent/'gap_audit'


def trace():
    import decoder as drl
    n = 25
    run_id = sha(DEST/'manifest.json')
    assert verify_inputs() == read(DEST/'manifest.json')['archive']
    model, c, p, kw = drl.setup(n)
    assert p==config(n)['profile'] and c==config(n)['config']
    select = model._select_node
    events = []

    def observe(log_p, mask):
        selected = select(log_p, mask)
        a = int(selected.item())
        if a in (0, 2*n+1):
            final = model._lazy_certificate_final_mask[0]
            assert not final[a]
            events.append(dict(action=a, base=int((~mask[0,1:n+1].bool()).sum()),
                               certified=[j+1 for j,v in enumerate(final[1:n+1].tolist()) if not v],
                               top=int(log_p[0].argmax())))
        return selected

    model._select_node = observe
    for row in dataset(n)[:-1]:
        i = row['i']
        saved = read(record_path(DEST,n,i,'DRL',0))
        validate(saved,row,'DRL',0,p,run_id)
        path = OUT/'traces'/f'{i:03d}.json'
        if path.exists():
            prior = read(path)
            assert prior['plan']==saved['audit']['plan_sha'] and prior['trace_code']==sha(HERE/'gap_trace.py')
            continue
        drl.lazy.clear()
        for key in drl.STATS:
            drl.STATS[key]=0
        events.clear()
        inp=drl.default_collate([tensors(row['sample'])])
        with drl.torch.no_grad():
            score,_,pi=model(inp,return_pi=True,state_kwargs=kw)
        assert pi[0].tolist()==saved['actions'] and abs(score.item()-saved['audit']['objective'])<.02
        assert drl.lazy.STATS['search_nodes']==saved['stats']['calls']
        assert [e['action'] for e in events]==[a for a in saved['actions'] if a in (0,2*n+1)]
        write(path,dict(i=i,scenario=row['scenario'],run_id=run_id,plan=saved['audit']['plan_sha'],
                        events=events,stats=drl.lazy.STATS,trace_code=sha(HERE/'gap_trace.py')))
        if i%20==19:
            print('Verified decoding and decision masks',i+1,flush=True)


if __name__=='__main__':
    trace()
