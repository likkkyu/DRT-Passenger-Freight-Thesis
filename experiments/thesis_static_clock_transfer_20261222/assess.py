from score_pair import *
import math
from collections import Counter
def calc(sample,routes):
    x=sample
    t=x['road_travel_time_matrix_hours'].double().tolist()
    w=x['time_windows'].double().tolist()
    typ=x['node_type'].tolist()
    late=wait=ride=trigger=passenger=on=0;total=0
    raw_ot=0.;extra=0;all_pax=0;flips=0;alter=0
    for r in routes:
        k=r[0]
        depart=max(10,w[k-1][0]-t[0][k])
        trigger+=int(depart+t[0][k]>w[k-1][0]+1.e-6)
        a=0;v=depart;z=depart;start={}
        for b in r:
            arr=v+t[a][b]
            alt=z+(t[a][b] if a else 0)
            opened,closed=w[b-1]
            v=max(arr,opened)+.05;z=max(alt,opened)+.05
            if b<=50:start[b]=v
            elif typ[b-1]:
                all_pax+=1
                ride+=(arr-start[b-50])*60
                wait+=max(opened-arr,0)*60
                passenger+=60*max(0,arr-closed)
            else:
                late+=60*max(arr-closed,0)
                extra+=60*max(alt-closed,0)
                on+=int(arr<=closed+1e-7)
                flips+=int(alt<=closed+1e-7<arr)
                total+=1
            a=b
        raw_ot+=200*max(v-depart+t[a][0]-3,0)
        alter+=int(v-depart+t[a][0]>3.0001)
    return dict(raw_ot=raw_ot,trigger=trigger,passenger=all_pax,goods=total,ontime=on,flips=flips,late=late,old_late=extra,passenger_late=passenger,wait=wait,ride=ride,over=alter)
def measure(sample,v,a,b):
    routes=v['paths'];z=calc(sample,routes)
    audit=audit_routes(sample,routes,physical)
    check(audit==v['audit'],'audit')
    raw=split_actions(v['act'],50)
    decline=[k for r in raw if len(r)<8 for k in r if k<=50]
    decline_p=sum(int(sample['node_type'][k-1]) for k in decline)
    check([r for r in raw if len(r)>=8]==routes and len(decline)==v['force'],'sanitization')
    check(a['done']==audit['completed']==z['passenger']+z['goods'] and a['trips']==len(routes),'ids')
    check(abs(a['J']-v['J'])<.002,'root forward')
    check(abs(b['cargo']-z['late'])<.02 and abs(a['cargo']-z['old_late'])<.02,'cargo',a,b,z)
    check(abs(b['ride']-z['ride'])<.03,'passenger convention')
    engine=RoadRouteEngine(sample,physical,profile)
    sol=engine.cost(routes)
    if sol:
        check(abs(sol['distance']-a['km'])<.005 and abs(sol['energy']-a['energy'])<.005,'replay')
        check(abs(b['overtime']-z['raw_ot'])<.004 and abs(sol['objective']+(Config.ALPHA_UNFULFILLED-Config.ALPHA_REJECT)*b['missed']+b['overtime']-b['J'])<.004,'score',sol,b,z)
    return dict(i=v['i'],hash=v['hash'],ok=int(audit['valid']),force=v['force'],forced_passenger=decline_p,
        explicit=v['act'].count(101),force_trip=sum(len(r)<8 for r in raw),missed=a['missed'],trips=len(routes),
        ot=b['overtime'],J=a['J'],fixed_J=b['J'],scalar=sol['objective'] if sol else None,root_ride=a['ride'],fixed_ride=b['ride'],
        native_over=b['excess'],**z)
def run_set(data,z,out,batchsize=32):
    records=[]
    for start in range(0,len(z),batchsize):
        vs=z[start:start+batchsize]
        batch=select_batch(data,[a['i'] for a in vs])
        a,b=dual(batch,[v['act'] for v in vs])
        for v,old,new in zip(vs,a,b):
            sample=data[v['i']]
            check(v['hash']==identity(sample),'row')
            records.append(measure(sample,v,old,new))
    table(out,records)
    return records
def main(out,src):
    verify_files()
    runs=rows(D/src/'summary.csv')
    data,h=opening(runs[0]['tag']);stats=[];diff=[]
    lock=read(R/'road_native_model_lock_v1.json')
    check(sha(R/'road_native_model_lock_v1.json')==read(R/(tags['native128']+'.json'))['model_lock_sha256'],'lock')
    for meta in runs:
        run=meta['run'];role=meta['role']
        d=R/run
        p=read(d/'protocol.json')
        check(h==p['pool_sha256'],'source')
        file=D/src/(run+'_'+role+'.jsonl')
        check(sha(file)==meta['log'],'frozen')
        z=list(map(json.loads,file.read_text().splitlines()))
        check([a['i'] for a in z]==p['validation_indices'],'valid')
        t=run_set(data,z,out/(file.stem+'.csv'))
        epoch=int(meta['epoch'])
        report=read(d/'report.json')
        old=None
        if role!='init':
            old=report['epochs'][epoch-1]['validation']
            if role=='best':
                def compare(r):
                    a=r['validation']
                    return (a['hard_invalid'],-a['service_rate_percent'],a['mean_cost'])
                check(epoch==min(report['epochs'],key=compare)['epoch'],'selection')
                if meta['tag']=='native512':
                    spec=next(a for a in lock['models'] if a['initial_model_seed']==int(meta['seed']))
                    check(spec['checkpoint_sha256']==meta['model_sha'] and spec['checkpoint_epoch']==epoch,'lock')
                    val=read(d/'independent_validation_best.json')
                    check(val['checkpoint_sha256']==meta['model_sha'] and val['pool_sha256']==h,'source')
                    for prev,q in zip(val['rows'],t):
                        check(q['i']==prev['pool_index'],'i')
                        diff.append(dict(seed=meta['seed'],i=q['i'],old=prev['objective_cost'],now=q['J'],delta=q['J']-prev['objective_cost'],
                            changed=int((prev['completed'],prev['vehicles'],prev['forced_underfilled_declines'])!=
                            (q['passenger']+q['goods'],q['trips'],q['force']))))
        for a in t:
            check(a['passenger']+a['goods']+a['force']+a['explicit']+a['missed']==50,'balance')
        row=dict(run=run,seed=meta['seed'],role=role,epoch=epoch,rows=len(t),
            completed=sum(a['passenger']+a['goods'] for a in t),
            **{k:sum(a[k] for a in t) for k in ('ok','passenger','goods','ontime','trips','trigger','explicit','force','forced_passenger','force_trip','missed','flips','wait','late','old_late','native_over')},
            affected=sum(a['trigger']>0 for a in t),alter_J=sum(abs(a['fixed_J']-a['J'])>.001 for a in t),
            diff_ride=sum(abs(a['root_ride']-a['fixed_ride'])>.002 for a in t),
            J=sum(a['J'] for a in t)/len(t),fixed_J=sum(a['fixed_J'] for a in t)/len(t),
            hist_J=old['mean_cost'] if old else None,hist_completed=round(old['mean_completed']*len(t)) if old else None,
            hist_force=old['forced_underfilled_declines'] if old else None)
        print(row['seed'],role,row['completed'],row['affected'],row['alter_J'],row['diff_ride'],row['ok'],flush=True)
        stats.append(row)
    table(out/'stats.csv',stats)
    if diff:table(out/'vs_record.csv',diff)
if __name__=='__main__':main(fresh(sys.argv[1]),sys.argv[2])
