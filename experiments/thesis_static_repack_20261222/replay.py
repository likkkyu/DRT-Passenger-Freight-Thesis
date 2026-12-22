"""Reconstruct dispatched routes directly from coordinates and event times. No calls to route search."""
from final_pool import *
def check(n,i,x,b,pool,row):
    coords=[x['depot']]+x['loc'];w=x['time_windows']
    lines=[dict(path=r,dep=b['pax']['departures'][j])for j,r in enumerate(b['original'])]
    seen=set()
    for idx in row['idx']:
        r=pool[idx];j=r['host']
        if j==-1:lines.append(r)
        else:assert j not in seen;lines[j]=r;seen.add(j)
    passenger=len(b['original']);expected={k for rr in b['original']+b['extra']for k in rr if k<=n}
    goods={k for rr in b['extra']for k in rr if k<=n}
    served=set();aboard=set();starts=[];ends=[]
    length=power=loadkm=mixed=buskm=0.;ontime=pax=shared=post=0;late={}
    dur=[];dep=[];item=[]
    freight=[];order_ids=[]
    def leg(a,c):return 10*math.hypot(coords[a][0]-coords[c][0],coords[a][1]-coords[c][1])
    for j,v in enumerate(lines):
        part=v['path'];t=v['dep']*60;start=t;last=0;locked_times={}
        assert t>=600-1e-7 and len(part)>=8
        isbus=j<passenger
        if isbus:
            base=b['original'][j];assert base==[a for a in part if x['node_type'][a-1]]
            assert abs(start-60*b['pax']['departures'][j])<=1.e-7
            u=0;c=start
            for a in base:
                c=max(w[a-1][0]*60,c+leg(u,a)*2.4)
                locked_times[a]=c;c+=3;u=a
            last_p=part.index(base[-1])
        else:assert not any(x['node_type'][a-1]for a in part)
        hold=set();riding={};h=kg=0
        for pos,a in enumerate(part+[0]):
            km=leg(last,a)
            length+=km;power+=km*.18*(10000+65*h+kg)/10000
            if isbus:
                buskm+=km;loadkm+=km*kg
                if h and km>0:mixed+=km*kg;aboard.update(hold&goods)
            t+=2.4*km
            if not a:break
            lo,hi=w[a-1];t=max(lo*60,t)
            if a in locked_times:
                assert t<=locked_times[a]+1.e-7;t=locked_times[a]
            else:assert h==0
            if a<=n:
                assert a in expected and a not in served and a not in hold and t<=hi*60+1.e-7
                hold.add(a);riding[a]=t+3
                if a in goods and isbus:
                    shared+=1;post+=int(pos>last_p)
                    item.append((j,a,pos>last_p))
            else:
                k=a-n
                assert k in hold
                hold.remove(k);served.add(k)
                if k in goods:
                    late[k]=max(0.,t-hi*60)
                    if isbus:assert late[k]<1.e-7
                    ontime+=int(late[k]<1.e-8)
                else:
                    pax+=1
                    assert t<=hi*60+1e-7 and t-riding[k]<=min(70,leg(k,a)*2.4+30)+1.e-7
            h+=round(x['demand_passenger'][a-1]*15)
            kg+=round(x['demand_cargo'][a-1]*20)
            assert 0<=kg<=20 and 0<=h<=15 and len(hold)<=6
            last=a;t+=3
        assert not h and not kg and not hold and t<=min(960.,start+180)+1.e-7
        if 'ret'in v:assert abs(t-v['ret']*60)<1.e-7
        if isbus:dep.append(start);dur.append(t)
        else:freight.extend([(start,1),(t+5,-1)])
    assert served==expected and set(late)==goods
    assert len(lines)<=math.ceil(n/6)
    chains=read(A/'access_a/fleet.json')
    info,=[z for z in chains if z['n']==n and z['i']==i]
    for c in info['chains']:
        for u,v in zip(c,c[1:]):assert dur[u]+5<=dep[v]+1.e-7
    peak=cur=0
    for t,k in sorted(freight,key=lambda v:(round(v[0],8),v[1])):
        cur+=k;peak=max(peak,cur)
    assert (peak,len(lines)-passenger,shared,len(aboard),ontime)==tuple(row[k]for k in ['peak','trips','moved','co','timely'])
    for k,a in late.items():assert abs(row['late'][str(k)]-a)<1.e-7
    for k,a in [('km',length),('energy',power),('minutes',sum(late.values()))]:assert abs(row[k]-a)<1.e-6
    return dict(confirmed=pax,goods=len(goods),post=post,kgkm=loadkm,mixed=mixed,buskm=buskm,util=loadkm/(20*buskm),
        peak_shift=max((dt-60*t for dt,t in zip(dur,b['pax']['returns'])),default=0),people=sum(round(x['demand_passenger'][k-1]*15) for k in expected-goods)),item
def verify(out):
    log=[];cpstat=[];poolstat=[];items=[];cuts=[]
    for n,i,x,b in locked():
        for label in ['first','expanded','final']:
            a,q=data(n,i,label);g=q['groups']
            assert q['id']==a['id']==b['id'] and not any(v['partial']for v in q['logs'].values())
            poolstat.append(dict(n=n,i=i,stage=label,paths=len(a['pool']),bus=sum(v['host']>=0 for v in a['pool']),
                nodes=sum(v['nodes']for v in q['logs'].values()),elapsed=q['elapsed']))
            assert abs(g['initial']['km']-b['full']['km'])<1e-7 and abs(g['initial']['energy']-b['full']['energy_kwh'])<1.e-7
            for tag,row in g.items():
                metrics,used=check(n,i,x,b,a['pool'],row)
                cap=g['pure' if tag.startswith('guard')else 'initial']
                assert row['trips']<=cap['trips'] and all(v<=cap['late'][k]+1.e-7 for k,v in row['late'].items())
                assert row['km']<=cap['km']+1.e-7 and row['energy']<=cap['energy']+1.e-7
                if not tag.endswith('flex'):assert row['peak']<=cap['peak']
                log.append(dict(n=n,i=i,stage=label,tag=tag,**metrics,**{k:v for k,v in row.items()if k not in ('idx','late')}))
                if label=='final' and tag in ['guard','guard_load']:
                    for j,k,tail in used:items.append(dict(n=n,i=i,tag=tag,host=j,k=k,after=int(tail)))
            if g['original']['trips']<g['pure']['trips']:
                o,p=g['original'],g['pure']
                cuts.append(dict(n=n,i=i,stage=label,orig=o['trips'],pure=p['trips'],guard=g['guard']['trips'],delta=o['km']-p['km'],
                    energy=o['energy']-p['energy'],peak=o['peak']-p['peak'],late=sum(v>p['late'][k]+1.e-7 for k,v in o['late'].items())))
            if label=='first' and n==100:
                cc=read(D/'pick100'/f'{n}_{i:02d}.json')
                for k in ['pure','original','guard','flex']:
                    tag='guard_flex'if k=='flex'else k
                    match=k in ['pure','original']or cc['pure']['idx']==g['pure']['idx']
                    c=cc[k];v=g[tag]
                    agree=c['trips']==v['trips'] and abs(c['km']-v['km'])<1.e-6
                    if match and c['opt']:assert agree
                    cpstat.append(dict(n=n,i=i,tag=tag,matched=int(match),same=int(agree),status=c['status'],proved=int(c['opt']),elapsed=c['elapsed']))
    assert len(log)==1920
    for f,d in [('plans',log),('pools',poolstat),('cp',cpstat),('parcels',items),('limits',cuts)]:table(out/(f+'.csv'),d)
    print(len(log),len(cpstat))
if __name__=='__main__':verify(fresh())
