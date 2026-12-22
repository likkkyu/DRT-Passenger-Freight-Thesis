from run import *
modes={0:'A',1:'B',2:'C',3:'D',4:'joint',6:'peak'}
def measure(s,r,q):
    n=len(s['loc'])//2;tw=s['time_windows']
    direct=lambda j:24*math.dist(s['loc'][j-1],s['loc'][j+n-1])
    excess={j:t-direct(j)for j,t in q['members'].items()}
    qty=lambda k:round(s['demand_passenger'][k-1]*15)
    goods={v for v in r if v<=n and not qty(v)}
    punctual={j for j in goods if q['time'][j+n]<=tw[j+n-1][1]+1e-10/60}
    return dict(total=sum(v*qty(j)for j,v in excess.items()),peak=max([0.]+list(excess.values())),
                people=sum(map(qty,excess)),timely=len(punctual),joint=len(q['co']&punctual),over29=sum(qty(j)for j,t in excess.items()if t>29))
def simulate(s,r,ref,mode):
    n=len(s['loc'])//2;xy=[s['depot']]+s['loc'];tw=s['time_windows'];old=ref['time']
    assert len(r)==len(old)>=8 and set(r)==set(old)
    u=0;t=ref['dep'];inside=set();co=set();members={};dates={};km=en=late=ride=0.
    p=lambda j:round(s['demand_passenger'][j-1]*15)
    f=lambda j:round(s['demand_cargo'][j-1]*20)
    assert t>=10
    for v in r+[0]:
        h=sum(map(p,inside));c=sum(map(f,inside));assert h<=15 and c<=20 and len(inside)<=6
        x=10*math.dist(xy[u],xy[v]);km+=x;en+=x*.18*(1+(65*h+c)/10000)
        if x>0 and h:co.update(j for j in inside if f(j))
        arr=t+x/25
        if not v:
            assert not inside and arr<=min(16,t0+3,ref['ret'])+1e-10
            break
        if not u:t0=t
        start=max(arr,tw[v-1][0]);k=(v-1)%n+1
        if v<=n:
            assert k not in inside
            if p(k)or mode==0:
                assert start<=old[v]+1e-10
                start=old[v]
            assert start<=tw[v-1][1]+1e-10
            inside.add(v)
        else:
            assert k in inside;inside.remove(k)
            if p(k):
                assert start<=min(old[v],tw[v-1][1])+1e-10
                minutes=(start-dates[k]-.05)*60
                assert minutes<=min(ref['members'][k],70,24*math.dist(xy[v],xy[k])+30)+1e-7
                members[k]=minutes;ride+=minutes*p(k)
            else:
                if mode in [0,1]:assert start<=old[v]+1e-10
                lag=max(0,arr-tw[v-1][1])
                assert lag<=max(0,old[v]-tw[v-1][1])+1e-10
                late+=60*lag
        dates[v]=start;t=start+.05;u=v
    assert mode==3 or ref['co']<=co
    assert km<=ref['km']+1e-8 and en<=ref['en']+1e-8 and late<=ref['late']+1e-7
    return dict(time=dates,ret=arr,km=km,en=en,late=late,members=members,ride=ride,co=co)
def main(out,traces):
    CAP=int(sys.argv[3]);assert CAP>0
    out.mkdir();start=time.process_time()
    tab={};detail=[];budget=[];examples=[]
    for d in ['formal','extra']:
        for row in rows(checked(P,d+'/runs.csv')):
            if 'prune' in row['method']:continue
            tag=(row['pool'],int(row['n']),int(row['i']),row['method'].split('_')[0],int(row['rep']))
            assert tag not in tab;tab[tag]=row
    with gzip.open(traces/'solutions.jsonl.gz')as trace,gzip.open(out/'people.jsonl.gz','xt',compresslevel=2)as persons:
        for a,(tag,s,trips)in enumerate(allcases()):
            z,runs=json.loads(next(trace));assert tuple(z)==tag and len(trips)==len(runs)
            old=tab.pop(tag)
            keys=dict(zip(('pool','n','i','method','rep'),tag))
            stats={k:Counter()for k in [-1]+list(modes)};peaks=0;people={};sec=0
            n=tag[1];cut=0
            for it,(r,(cnt,num,plans,second))in enumerate(zip(trips,runs)):
                q=check(s,r);base=measure(s,r,q)
                for k,j in q['members'].items():people[k]=[round(s['demand_passenger'][k-1]*15),j]
                assert all(plans[i][0]>=plans[i+1][0]-1e-7 for i in range(3))
                assert plans[2][0]<=min(plans[j][0]for j in (4,5,6))+1e-7
                assert plans[4][2]>=max(plans[j][2]for j in (0,1,2,5,6))
                peaks=max(peaks,plans[5][1]);sec+=int(second>0);cut+=int(max(cnt,second)>=CAP)
                cache={}
                for m,acc in stats.items():
                    if m<0:u,d,rr=q,base,r
                    else:
                        total,peak,joint,seq=plans[m];rr=seq or r
                        if seq:
                            key=(m==0,m==1,m==3,tuple(rr))
                            if key not in cache:cache[key]=simulate(s,rr,q,m)
                            u=cache[key];d=measure(s,rr,u)
                        else:u,d=q,base
                        close(total,d['total']);close(peak,d['peak']);assert joint==d['joint']
                        for k,j in u['members'].items():people[k].append(j)
                    prev=acc['peak'];acc.update(d);acc['peak']=max(prev,d['peak'])
                    acc['km']+=u['km'];acc['energy']+=u['en'];acc['late']+=u['late']
                    acc['co']+=len(u['co']);acc['loss']+=len(q['co']-u['co']);acc['gain']+=len(u['co']-q['co'])
                    acc['changed']+=int(rr!=r);acc['trips']+=1
                    acc['better']+=int(base['total']>d['total']+1e-7)
                    acc['advanced']+=sum(people[k][0]for k,j in u['members'].items()if j<q['members'][k]-1e-7)
                    acc['retime']+=sum(v<=n and v not in q['members'] and abs(q['time'][v]-u['time'][v])>1e-9 for v in r)
                    acc['push']+=sum(v>n and u['time'][v]>q['time'][v]+1e-9 for v in r)
                    acc['dispatch']+=int(abs(max(10,s['time_windows'][rr[0]-1][0]-10*math.dist(s['depot'],s['loc'][rr[0]-1])/25)-q['dep'])>1e-9)
                if plans[2][2]<plans[4][2] or plans[2][1]>plans[6][1]+1e-7:
                    examples.append(dict(**keys,trip=it,base=base['total'],sumC=plans[2][0],maxC=plans[2][1],jointC=plans[2][2],sumF=plans[4][0],jointF=plans[4][2],sumM=plans[6][0],maxM=plans[6][1]))
            for name in ('people','trips','timely'):assert stats[-1][name]==int(old[name])
            close(stats[-1]['total'],float(old['extra']))
            close(stats[6]['peak'],peaks)
            for m,acc in stats.items():
                assert acc['people']==stats[-1]['people'] and acc['timely']>=stats[-1]['timely']
                detail.append(dict(**keys,mode=modes.get(m,'base'),**acc))
            budget.append(dict(**keys,trips=len(trips),states=sum(x[0]+x[3] for x in runs),largest=max(max(x[0],x[3]) for x in runs),leaves=sum(x[1]for x in runs),cut=cut,second=sec))
            persons.write(json.dumps([tag,people],separators=(',',':'))+'\n')
            if a%2200==2199:print(tag,round(time.process_time()-start,2),flush=True)
        assert not tab and next(trace,None)is None
    table(out/'runs.csv',detail);table(out/'budget.csv',budget)
    if examples:table(out/'trade.csv',examples)
    print(a+1,len(examples),sum(z['cut']for z in budget),time.process_time()-start,flush=True)
if __name__=='__main__':main(*(D/z for z in sys.argv[1:3]))
