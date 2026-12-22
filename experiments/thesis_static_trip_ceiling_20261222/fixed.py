"""When pickup times are locked, passenger visits and every pickup form a chain.
Use a direct enumeration independent of forward DP. A unchanged witness remains
optimal if it meets the extra constraints. A zero count gain is also an upper
bound of zero. Only trips with a change in A can need further checking."""
from core import *
from study import record
from validate import timeline
from collections import defaultdict
from statistics import fmean

def enumerate_fixed(s,path,old):
    n=s.n
    chain=[a for a in path if a<=n or s.pax[a]]
    best=(old['count'],old['minutes'],old['km'])
    result=list(path)
    calls=0
    def visit(t,last,km,core,goods,h,load,onboard,late,minutes,seq):
        nonlocal best,result,calls
        calls+=1
        if late>best[0] or km>old['km']+1.e-9:return
        if core==len(chain) and not goods:
            d=s.d(last,0)
            if t+d/25>old['end']+1.e-12 or km+d>old['km']+1.e-9:return
            rank=late,minutes,km+d
            if rank<best:
                best=rank
                result=seq
            return
        if core<len(chain):
            k=chain[core]
            dist=s.d(last,k)
            start=old['times'][k]
            if t+dist/25>start+1.e-12:return
            qty=onboard+(1 if k<=n else -1)
            if qty<=6 and load+s.kg[k]<=20 and h+s.pax[k]<=15:
                more=goods if s.pax[k] else goods+(k+n,)
                visit(start+.05,k,km+dist,core+1,more,h+s.pax[k],load+s.kg[k],qty,late,minutes,seq+[k])
        for index,k in enumerate(goods):
            d=s.d(last,k)
            a=t+d/25
            u,v=s.tw[k]
            start=max(a,u)
            if start>old['times'][k]+1.e-12:continue
            visit(start+.05,k,km+d,core,goods[:index]+goods[index+1:],h,load+s.kg[k],onboard-1,
                  late+(a>v),minutes+max(0.,a-v)*60,seq+[k])
    visit(old['depart'],0,0.,0,(),0,0,0,0,0.,[])
    return result,calls

def main(d,out):
    freeze()
    source=json.loads((d/'meta.json').read_text())['source']
    wmap=defaultdict(list)
    with (d/'witnesses.jsonl').open() as f:
        for line in f:
            r=json.loads(line)
            if r['phase']=='A':wmap[r['n'],r['i'],r['method'],r['rep']].append(r)
    groups=defaultdict(list)
    base={(int(r['n']),int(r['i']),r['method'],int(r['rep'])):r for r in rows(d/'runs.csv') if r['phase']=='A'}
    runs=[]
    with (out/'witnesses.jsonl').open('x') as w:
        for n,i,x,arms in cases(source):
            s=Instance(x,n)
            for (m,j),r in arms.items():
                key=n,i,m,j
                b=base.pop(key)
                it=list(trips(n,r['actions']))
                totals=Counter(dict(gain=0,minutes_saved=0.,km_delta=0.,energy_delta=0.,changed=0,calls=0))
                for item in wmap.pop(key,[]):
                    path=it[item['trip']]
                    check(item['old']==path,'trip')
                    old=s.replay(path)
                    z,calls=enumerate_fixed(s,path,old)
                    totals['calls']+=calls
                    if z==path:continue
                    tw=s.tw.copy()
                    for a in path:
                        if a<=n and not s.pax[a]:
                            s.tw[a]=(old['times'][a],old['times'][a])
                    plan=s.replay(z,old,'A')
                    s.tw=tw
                    vals,witness=record(s,path,old,'A',(z,plan,calls))
                    check(not vals['pickup_later'] and not vals['pickup_earlier'] and vals['gain']<=item['gain'],'subset')
                    if not vals['gain'] and vals['fewer_minutes']<=1e-8:continue
                    totals.update(dict(gain=vals['gain'],minutes_saved=vals['fewer_minutes'],km_delta=vals['km_delta'],
                                       energy_delta=vals['energy_delta'],changed=1))
                    proof=dict(n=n,i=i,method=m,rep=j,trip=item['trip'],phase='D',old=path,**witness)
                    prior=timeline(x,n,path)
                    fixed_windows=list(x['time_windows'])
                    for a in path:
                        if a<=n and not s.pax[a]:
                            start=prior['time'][a]/60
                            fixed_windows[a-1]=[start,start]
                    timeline(dict(x,time_windows=fixed_windows),n,path,proof,prior)
                    print(json.dumps(proof,separators=(',',':')),file=w)
                check(totals['gain']<=int(b['gain']),'counts')
                totals['after']=int(b['ontime'])+totals['gain']
                runs.append(dict(n=n,i=i,method=m,rep=j,**totals))
                groups[n,m].append(totals)
    check(not base and not wmap,'incomplete')
    table(out/'runs.csv',runs)
    means=[]
    for (n,m),v in sorted(groups.items()):
        means.append(dict(n=n,method=m,repeats=len(v),**{k:fmean(a[k] for a in v) for k in v[0]}))
    table(out/'summary.csv',means)
    print(len(runs),sum(r['calls'] for r in runs))

if __name__=='__main__':main(P/sys.argv[1],output(sys.argv[2]))
