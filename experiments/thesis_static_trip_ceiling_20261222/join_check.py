"""Verify selected transfers and combine only disjoint changes on the same archived plan."""
from core import *
from collections import defaultdict
from statistics import fmean
from validate import timeline

def check_path(n,x,seq,depart,latest,windows):
    # Independent schedule in minutes. All services other than the transferred parcel are fixed.
    def xy(a):return x['loc'][a-1] if a else x['depot']
    def km(a,b):return math.dist(xy(a),xy(b))*10
    t=depart
    at=0
    carry=set()
    kg=h=0
    length=energy=0.
    delays={}
    check(len(seq)>=8 and len(seq)==len(set(seq)),'size')
    for a in seq:
        d=km(at,a)
        length+=d
        energy+=d*.18*(1+(kg+65*h)/10000)
        arr=t+2.4*d
        t=windows[a]
        lo,hi=x['time_windows'][a-1]
        check(t>=max(lo*60,arr)-1.e-8,'start')
        if a<=n:
            carry.add(a)
            check(t<=hi*60+1.e-8,'pickup')
        else:
            carry.remove(a-n)
            if x['node_type'][a-1]:
                check(t<=hi*60+1.e-8 and t-windows[a-n]-3<=min(70,30+2.4*km(a,a-n))+1.e-8,'passenger')
            else:delays[a-n]=max(0,t-hi*60)
        h+=round(x['demand_passenger'][a-1]*15)
        kg+=round(x['demand_cargo'][a-1]*20)
        check(0<=h<=15 and 0<=kg<=20 and len(carry)<=6,'load')
        t+=3
        at=a
    d=km(at,0)
    check(not carry and h==kg==0 and t+2.4*d<=min(latest,depart+180,960)+1.e-8,'depot')
    return length+d,energy+.18*d,delays

def main(src,out):
    freeze()
    selected=defaultdict(list)
    with (P/(src+'_move')/'witnesses.jsonl').open() as fd:
        for line in fd:
            v=json.loads(line)
            selected[v['i'],v['method'],v['rep'],v['mode']].append(v)
    def key(v):return int(v['i']),v['method'],int(v['rep'])
    used=defaultdict(set)
    inside={}
    for phase,sub in [('D','_d'),('B','_a')]:
        with (P/(src+sub)/'witnesses.jsonl').open() as fd:
            for line in fd:
                v=json.loads(line)
                if v['n']==200 and v['phase']==phase:used[key(v),phase].add(v['trip'])
        for v in rows(P/(src+sub)/'runs.csv'):
            if v['n']=='200' and v.get('phase','D')==phase:
                inside[key(v),phase]=dict(gain=int(v['gain']),km=float(v['km_delta']),energy=float(v['energy_delta']),
                    minutes=float(v['minutes_saved'] if phase=='D' else v['fewer_minutes']),after=float(v['after']))
    refs={key(v):v for v in rows(P/(src+'_move')/'runs.csv')}
    report=[]
    for n,i,x,arms in cases(src):
        if n!=200:break
        for (m,j),r in arms.items():
            run=i,m,j
            ref=refs.pop(run)
            before=list(trips(n,r['actions']))
            for mode in ('same_km_pick','same_km','allow_km'):
                chosen=selected.pop((i,m,j,mode),[])
                check(len(chosen)==int(ref[mode]),'number')
                disjoint=set()
                effects=[]
                for v in chosen:
                    a,b,k=v['donor'],v['receiver'],v['k']
                    check(a!=b and not {a,b}&disjoint,'reuse')
                    disjoint.update((a,b))
                    donor=before[a]
                    recipient=before[b]
                    check(k in donor and not x['node_type'][k-1] and any(x['node_type'][z-1] for z in recipient),'cargo')
                    strip=lambda p:[w for w in p if w not in (k,n+k)]
                    check(strip(donor)==v['first'] and strip(v['second'])==recipient and
                          sorted(donor+recipient)==sorted(v['first']+v['second']),'pairs')
                    dm=de=0.
                    for orig,seq in ((donor,v['first']),(recipient,v['second'])):
                        base=timeline(x,n,orig)
                        windows=base['time'].copy()
                        windows.update({k:v['take']*60,n+k:v['drop']*60})
                        km,energy,times=check_path(n,x,seq,base['begin'],base['end'],windows)
                        dm+=km-base['length']
                        de+=energy-base['power']
                        if seq==v['first']:
                            old=base['time'][k+n]-x['time_windows'][k+n-1][1]*60
                            check(old>1.e-8 and (mode!='same_km_pick' or windows[k]<=base['time'][k]+1.e-8),'pickup')
                        else:check(times[k]<1.e-8,'delivery')
                    check((mode=='allow_km' or dm<=1.e-8) and abs(dm-v['delta'])<1.e-8 and abs(de-v['energy'])<1.e-8,'costs')
                    effects.append((a,b,k,old,dm,de))
                check(abs(sum(v[3] for v in effects)-float(ref[mode+'_late_saved']))<1e-6,'saved')
                if mode=='allow_km':continue
                phase='D' if mode=='same_km_pick' else 'B'
                # Keep all within-trip changes, exclude every overlapping transfer.
                use=[v for v in effects if not set(v[:2])&used[run,phase]]
                base=inside[run,phase]
                report.append(dict(i=i,method=m,rep=j,phase=phase,extra=len(use),gain=base['gain']+len(use),
                    after=base['after']+len(use),minutes=base['minutes']+sum(v[3] for v in use),
                    km=base['km']+sum(v[4] for v in use),energy=base['energy']+sum(v[5] for v in use),
                    added_ids=' '.join(str(v[2]) for v in use)))
    check(not selected and not refs,'coverage')
    table(out/'runs.csv',report)
    result=[]
    for m,q in sorted({(v['method'],v['phase']) for v in report}):
        vs=[v for v in report if (v['method'],v['phase'])==(m,q)]
        result.append(dict(method=m,phase=q,reps=len(vs),**{k:fmean(r[k] for r in vs)
              for k in ('extra','gain','after','minutes','km','energy')}))
    table(out/'summary.csv',result)
    print(len(report))

if __name__=='__main__':main(sys.argv[1],output(sys.argv[2]))
