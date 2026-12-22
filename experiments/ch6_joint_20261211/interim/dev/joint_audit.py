"""Postprocessing only. Use 'python audit.py partial' for a smoke test."""
from pathlib import Path
from collections import Counter,defaultdict
import sys,csv,gzip,json
import numpy as np
out=Path(__file__).resolve().parent
src=out.parents[1]/'thesis_research_20261107'
sys.path.insert(0,str(src))
from run_dynamic_stochastic_epoch import fingerprints,C,PROFILE,ThresholdEngine,LognormalTravelField
base=src/'dynamic_equal_epoch_budget_20261127'
samples,_=fingerprints(base/'cases.pt')
arms=['D1-SP','D2-SP','D1-SP-5','D2-SP-5']
risk=['R5','R10','R20']
partial=len(sys.argv)>1
rows=[]; groups=defaultdict(lambda:defaultdict(list))
def close(a,b): assert abs(a-b)<1e-5,(a,b)
def audit(d,name,r):
    assert r['budget_seconds']==.05 and r['cap']==5 and r['minimum']==4
    ev=r['log']; ps=r['promises']
    accepted={e['order']:e for e in ev if e['event']=='accept'}
    sv={e['node']:e for e in ev if e['event']=='service'}
    assert set(sv)==set(accepted)|{v+50 for v in accepted} and len(sv)==sum(e['event']=='service' for e in ev)
    assert len(accepted)==r['completed']==len(ps)==sum(e['event']=='accept' for e in ev)
    x=dict(scene=i,rep=j,cv=cv,arm=name)
    y=Counter(dict.fromkeys('accepted closed joint pax cargo dyn dynF dynOK allOK cargoDone over5 over10 ride ride5 pickup paxDrop trip long late km mins active activeF startRisk nominalRisk lastRisk noActiveLong activeLong noActive activeCargoLong activeCargo removedLong avoided emerged returnSaving caseNom caseEarly caseLast upshift rideExcess afterClose'.split(),0))
    group=groups[cv,name]
    delays={}
    for v,acc in accepted.items():
        a,b=sv[v],sv[v+50];promise=ps[str(v)]
        assert promise['trip']==a['trip']==b['trip']==acc['trip'] and acc['time']==promise['accept_time']
        assert acc['time']<=a['start']<=a['finish']<=b['start']
        pax=d['types'][v-1]==1;dyn=d['rel'][str(v)]>1e-7
        closed=b['finish']<=360.0000001
        ok=closed and a['start']<=hi[v-1]+.006 and b['arrival']<=hi[v+49]+.006
        y['accepted']+=1;y['closed']+=closed;y['dyn']+=closed and dyn;y['afterClose']+=not closed
        if pax:
            y['pax']+=1
            u=max(a['start']-promise['pickup_start'],0)
            excess=max(0,b['start']-a['finish']-min(70,k*dist[v][v+50]+30))
            y['over5']+=u>5.006;y['over10']+=u>10.006;y['upshift']+=u
            y['ride']+=excess>.006;y['ride5']+=excess>5.006;y['rideExcess']+=excess
            y['pickup']+=a['start']>hi[v-1]+.006;y['paxDrop']+=b['arrival']>hi[v+49]+.006
            group['delay'].append(u);group['rideExcess'].append(excess)
            delays[v]=(a['start'],b['start']-a['finish'],u)
            ok=ok and excess<=.006
        else:
            y['cargo']+=1;y['cargoDone']+=closed;y['allOK']+=ok
            y['dynF']+=closed and dyn;y['dynOK']+=ok and dyn
        y['joint']+=ok
    y['any5']=int(y['over5']>0);y['anyRide']=int(y['ride']>0)
    assert y['dyn']==r['dynamic_completed']
    bytrip=defaultdict(list)
    for e in ev:
        if 'trip' in e:bytrip[e['trip']].append(e)
    for trip,es in bytrip.items():
        t0,=[e['time'] for e in es if e['event']=='trip_start']
        end,=[e['time'] for e in es if e['event']=='return']
        legs=[e for e in es if 'leg_start' in e['event']]
        active=[e['order'] for e in es if e['event']=='accept' and 'plan_pool' in e]
        af=sum(d['types'][v-1]!=1 for v in active)
        y['active']+=len(active);y['activeF']+=af
        t=t0;prev=0
        for seq,e in enumerate(legs):
            v=e.get('target',0);assert e['source']==prev
            km=dist[prev][v];y['km']+=km
            if cv:close(km*k,e['nominal_travel'])
            if cv:
                draw=field.draw(km*k,e['time'],prev,v,e['vehicle'],trip,e['traffic_traversal'])
                close(draw.actual,e['actual_travel'])
            t+=km*k
            if v:t=max(t,lo[v-1])+3
            prev=v
        assert prev==0
        last=legs[-1];pred=last['time']+last.get('nominal_travel',km*k)-t0
        long=end-t0>180.006
        y['trip']+=1;y['long']+=long;y['mins']+=end-t0;y['late']+=end>360.006
        y['noActive']+=not active;y['activeCargo']+=af>0
        if long:
            group['overrun'].append(end-t0-180)
            y['noActiveLong']+=not active;y['activeLong']+=bool(active);y['activeCargoLong']+=af>0
            y['nominalRisk']+=t-t0>180.006;y['lastRisk']+=pred<=180.006
        if cv:close(end,last['time']+last['actual_travel'])
        # Conditional deletion on final sequence, not a new dispatch optimization.
        drop={v for v in active if d['types'][v-1]!=1}
        dropped=drop|{v+50 for v in drop}
        def replay(skip):
            clock=t0;node=0;idx=legs[0]['traffic_traversal']
            for arc in legs:
                dest=arc.get('target',0)
                if dest in skip:continue
                clock+=field.draw(k*dist[node][dest],clock,node,dest,arc['vehicle'],trip,idx).actual
                if dest:clock=max(clock,lo[dest-1])+3
                node=dest;idx+=1
            return clock
        if cv:
            close(replay(set()),end)
            if drop:
                alt=replay(dropped)
                y['removedLong']+=alt-t0>180.006
                y['avoided']+=long and alt-t0<=180.006
                y['emerged']+=not long and alt-t0>180.006
                y['returnSaving']+=end-alt
        if long:
            if t-t0>180.006:y['caseNom']+=1
            elif pred>180.006:y['caseEarly']+=1
            else:y['caseLast']+=1
        # Reconstruct the departure manifest using immutable first pickup / delivery forecasts.
        origin=[]
        for e in es:
            if e['event']=='accept' and 'plan_pool' not in e:
                v=e['order'];p=ps[str(v)];origin.extend([(p['pickup_start'],v),(p['delivery_arrival'],v+50)])
        assert len(origin)>=8
        t=t0;prev=0
        for a,v in sorted(origin):
            arr=t+k*dist[prev][v];t=max(arr,lo[v-1])
            close(t if v<=50 else arr,a)
            t+=3;prev=v
        slack=180-(t+k*dist[prev][0]-t0)
        assert slack>=-.00601
        y['startRisk']+=long and slack<5
        y['tight']+=int(slack<5);y['loose']+=int(slack>=5)
    assert y['trip']==r['trips'] and y['active']==r['active_insertions']
    ms=[1000*e['elapsed_seconds'] for e in r['epochs']]
    group['ms'].extend(ms)
    x.update(y);x.update(epochs=len(ms),over50=sum(v>50 for v in ms),maxms=max(ms))
    rows.append(x)
    return delays
for i,sample in enumerate(samples):
    eng=ThresholdEngine(sample,C,PROFILE,4,vehicles=9);k=60/eng.c['VEHICLE_SPEED'];dist=eng.distance
    lo,hi=(sample['time_windows'].double().numpy().T-10)*60
    inputs=json.loads((base/f'synthetic_{i:03}.json').read_text())
    fixed=json.loads((out.parent/'ch5_stability_20261211'/f'synthetic_{i}_0.json').read_text())
    for cv in [0,10,20]:
        for j in range(5 if not cv else 30):
            field=LognormalTravelField(26121100+i,j,cv/100,.5,30)
            files=[(out.parent/'ch5_stability_20261211'/f'synthetic_{i}_{j}.json',arms)] if not cv else [(out/'raw'/f'joint_{i}_{j}_{cv}.json.gz',arms)]
            if False:files.append((out/'raw'/f'reserve_{i}_{j}_20.json.gz',risk))
            bundles={}
            for path,labels in files:
                if partial and not path.exists():continue
                with (gzip.open(path) if cv else open(path)) as f:d=json.load(f)
                assert d['scene']==i and d['repeat']==j and d.get('cv',0)==cv and d['initial']==fixed['initial']
                assert d['types']==fixed['types'] and d['rel']==inputs['releases'] and d['deadlines']==inputs['deadlines']
                assert set(d['results'])==set(labels)
                for name in labels:bundles[name]=audit(d,name,d['results'][name])
            for left,right in [(arms[0],arms[1]),(arms[2],arms[3]),(arms[1],arms[3])]+[(arms[3],a) for a in risk]:
                if left not in bundles or right not in bundles:continue
                a,b=bundles[left],bundles[right]
                for v in a.keys()&b.keys():
                    groups[cv,left+'>'+right]['paired'].append([z-w for w,z in zip(a[v],b[v])])
print(len(rows))
if not partial:
 assert len(rows)==8320
 with open(out/'interim/runs.csv','w') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
 rec={}
 for (cv,name),g in groups.items():
    rec[str(cv)+name]={key:([len(v),np.mean(v,axis=0).tolist()] if key=='paired' else np.percentile(v,[50,95,99,100]).tolist() if v else []) for key,v in g.items()}
 (out/'interim/tails.json').write_text(json.dumps(rec,indent=2))
