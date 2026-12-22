"""Aggregate paired before/after traces on the original frozen inputs, including changed and unchanged cases."""
from assess import *
def verify_scene(x,v):
    audit=audit_routes(x,v['paths'],physical)
    check(audit==v['audit'] and audit['valid'],'feasibility',v['i'])
    a=calc(x,v['paths'])
    check(a['trigger']==0,'first')
    raw=split_actions(v['act'],50)
    short=[q for r in raw if len(r)<8 for q in r if q<=50]
    check([r for r in raw if len(r)>=8]==v['paths'] and len(short)==v['force'],'withdraw')
    completed=a['goods']+a['passenger']
    check(completed==audit['completed'],'load')
    missing=50-completed-v['force']-v['act'].count(101)
    check(missing>=0,'balance')
    lim=RoadRouteEngine(x,physical,profile).cost(v['paths'])
    check(lim and abs(lim['objective']+175*missing+a['raw_ot']-v['J'])<.004,'independent',v['i'],lim,a,v['J'])
    return dict(completed=completed,pax=a['passenger'],goods=a['goods'],ontime=a['ontime'],km=lim['distance'],trips=len(v['paths']),
                rejected=v['act'].count(101),withdraw=v['force'],withdraw_pax=sum(int(x['node_type'][k-1]) for k in short),
                missing=missing,J=v['J'],scalar=lim['objective'],ot=a['raw_ot'],late=a['late'])
def run(out,source):
    verify_files()
    meta=rows(D/source/'meta.csv')
    data,h=opening(meta[0]['source'])
    detail=[];stats=[];changes=[]
    for m in meta:
        check(h==m['sha'],'pool')
        seed=int(m['seed'])
        src=m['source']
        valid=src=='native512'
        f=D/source/f'seed{seed}.jsonl'
        trials=list(map(json.loads,f.read_text().splitlines()))
        protocol=read(R/f'road_native_formal_n512_seed{seed}_v1/protocol.json')
        items=protocol['validation_indices'] if valid else list(range(128))
        check([r['i'] for r in trials]==items,'ids')
        record=read(R/f'road_native_formal_test_v1_neural_seed{seed}_decoder_v2_cost_v2.json')
        check(record['checkpoint_sha256']==m['checkpoint'],'checkpoint')
        group=[]
        for row in trials:
            i=row['i'];x=data[i]
            a=row['before'];b=row['after']
            check(a['hash']==b['hash']==identity(x),'sample')
            old=verify_scene(x,a)
            new=verify_scene(x,b)
            changed=a['paths']!=b['paths']
            e=a['events']
            if not valid:
                ref=record['rows'][i]
                check(ref['test_index']==i,'ref')
                if row['same']:check(abs(ref['objective_cost']-old['scalar'])<1e-6,'score')
            if not e:check(not changed and abs(a['J']-b['J'])<.001,'no opportunity')
            if changed:
                t=e[0]['t']
                check(a['act'][:t]==b['act'][:t] and a['act'][t]==0 and b['act'][t]==e[0]['next_action'],'first deviation')
            ratio_gained=old['missing']-new['missing']
            detailrow=dict(source=src,seed=seed,i=i,original_match=int(row['same']),J_error=a['J']-row['reference'],
                repeated=int(bool(e)),rerun=int(row['rerun']),different=int(changed),count=len(e),remaining=e[0]['pending'] if e else 0,
                available=e[0]['pickups'] if e else 0,can_reject=e[0]['decline'] if e else 0,steps_with_alternative=sum(q['finite']>0 for q in e),
                forced_stays=sum(q['finite']==0 for q in e),after_repeats=len(b['events']),
                **{'old_'+k:z for k,z in old.items()},**{'new_'+k:z for k,z in new.items()},
                **{'d_'+k:new[k]-z for k,z in old.items()})
            group.append(detailrow)
            if changed:changes.append(detailrow)
        detail.extend(group)
        counts={k:sum(a[k] for a in group) for k in group[0] if k.startswith(('old_','new_','d_')) or k in ('repeated','rerun','different','original_match')}
        stats.append(dict(source=src,seed=seed,n=len(group),**counts,max_J_diff=max(abs(q['J_error']) for q in group)))
        print(seed,len(group),counts['original_match'],counts['repeated'],counts['different'],counts['d_completed'],counts['old_missing'],counts['new_missing'],stats[-1]['max_J_diff'],flush=True)
    table(out/'cases.csv',detail);table(out/'stats.csv',stats)
    if changes:table(out/'changes.csv',changes)
if __name__=='__main__':run(fresh(sys.argv[1]),sys.argv[2])
