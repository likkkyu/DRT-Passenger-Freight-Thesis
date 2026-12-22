"""Restricted before-dispatch reassignment, no transshipment."""
from core import *
from isolate import can_serve
from collections import defaultdict
from functools import lru_cache
from statistics import fmean

class Trip:
    def __init__(self,s,p):
        self.s=s
        self.p=p
        self.b=s.replay(p)
        self.pax=[a for a in p if s.pax[a]]
        self.gaps=[]
        last=kg=cnt=0
        ready=self.b['depart']
        for a in p+[0]:
            end=self.b['times'][a] if a else self.b['end']
            self.gaps.append((last,ready,a,end,kg,cnt))
            ready=end+.05
            kg+=s.kg[a]
            cnt+=1 if a<=s.n else -1
            last=a
    def remove(self,k):
        new=[a for a in self.p if a not in (k,k+self.s.n)]
        return new,sum(self.s.d(a,b) for a,b in zip([0]+new,new+[0]))-self.b['km']
    def insertions(self,k):
        s=self.s
        load=s.kg[k]
        z=s.n+k
        d=s.d
        lo,hi=s.tw[k]
        start,end=s.tw[z]
        for i,(a,t,b,u,kg,h) in enumerate(self.gaps):
            if kg+load>20 or h>=6 or t>=hi+1e-12:continue
            take=max(lo,t+d(a,k)/25)
            if take>hi+1e-12:continue
            finish=take+.05
            if finish+d(k,b)/25>u+1e-12:continue
            dk=d(a,k)+d(k,b)-d(a,b)
            for j in range(i,len(self.gaps)):
                c,v,e,y,f,g=self.gaps[j]
                if f+load>20 or g>=6:break
                if j==i:c,v=k,finish
                if v>end+1e-12:break
                drop=max(start,v+d(c,z)/25)
                if drop<=end and drop+.05+d(z,e)/25<=y+1e-12:
                    yield dk+d(c,z)+d(z,e)-d(c,e),i,j,take,drop

def match(edges):
    # Exact matching by branching on a vertex. Fewer total km on cardinality ties.
    adjacency=defaultdict(set)
    for i,j in edges:
        adjacency[i].add(j)
        adjacency[j].add(i)
    @lru_cache(None)
    def best(vertices):
        if not vertices:return (0,0.,())
        i=min(vertices,key=lambda k:(len(adjacency[k]&vertices),k))
        rest=vertices-{i}
        result=best(rest)
        for j in sorted(adjacency[i]&rest):
            pair=tuple(sorted((i,j)))
            size,length,selected=best(rest-{j})
            result=min(result,(size-1,length+edges[pair][0],(pair,)+selected))
        return result
    choice=best(frozenset(adjacency))[2]
    check(len({x for pair in choice for x in pair})==len(choice)*2,'conflict')
    best.cache_clear()
    return [edges[p] for p in choice]

def validate_move(orig,path,fixed):
    s=orig.s
    stops=orig.b['times']
    kept=lambda p:[a for a in p if a in stops and a in path]
    check(kept(path)==kept(orig.p) and len(set(path))==len(path)>=8,'changed order')
    cur=orig.b['depart']*60
    km=energy=0.
    active=set()
    h=f=last=0
    for a in path:
        distance=10*math.hypot(s.xy[a][0]-s.xy[last][0],s.xy[a][1]-s.xy[last][1])
        km+=distance
        energy+=distance*(.18+.000018*(65*h+f))
        cur+=distance*2.4
        start=(stops[a] if a in stops else fixed[a])*60
        check(cur<=start+1e-8 and start>=s.tw[a][0]*60-1e-8,'time')
        if a<=s.n or a in fixed or s.pax[a]:check(start<=s.tw[a][1]*60+1.e-8,'late')
        if a<=s.n:active.add(a)
        else:active.remove(a-s.n)
        f+=s.kg[a]
        h+=s.pax[a]
        check(0<=f<=20 and 0<=h<=15 and len(active)<=6,'load')
        cur=start+3
        last=a
    back=s.d(last,0)
    check(not active and not h and not f and cur+back*2.4<=orig.b['end']*60+1e-8,'return')
    return km+back-orig.b['km'],energy+.18*back-orig.b['energy']

def analyze(s,it,items,meta,out):
    t=[Trip(s,p) for p in it]
    scopes=['same_km_pick','same_km','allow_km']
    opts={m:{} for m in scopes}
    nums=Counter(dict(issues=len(items),other_possible=0,can_release=0,can_insert=0,can_save_km=0,can_keep_pick=0))
    for h,k in items:
        donor=t[h]
        check(k in donor.p and donor.b['delays'][k+s.n]>0 and not can_serve(s,donor.b,donor.pax,k),'source')
        targets=[r for r,y in enumerate(t) if r!=h and y.pax]
        nums['other_possible']+=int(any(can_serve(s,t[r].b,t[r].pax,k) for r in targets))
        if len(donor.p)<=8:continue
        nums['can_release']+=1
        new,dk=donor.remove(k)
        found=set()
        for r in targets:
            for add,i,j,take,drop in t[r].insertions(k):
                total=dk+add
                edge=tuple(sorted((h,r)))
                candidate=(total,h,r,k,i,j,take,drop)
                for m in scopes:
                    if m!='allow_km' and total>1e-9:continue
                    if m=='same_km_pick' and take>donor.b['times'][k]+1.e-12:continue
                    found.add(m)
                    opts[m][edge]=min(candidate,opts[m].get(edge,candidate))
        for k0,m in zip(('can_keep_pick','can_save_km','can_insert'),scopes):nums[k0]+=int(m in found)
    previous=0
    for m in scopes:
        choices=match(opts[m])
        check(len(choices)>=previous,'scope')
        previous=len(choices)
        nums[m]=len(choices)
        nums[m+'_km']=nums[m+'_energy']=nums[m+'_late_saved']=0.
        nums[m+'_later_pick']=0
        for delta,h,r,k,i,j,take,drop in choices:
            moved={k:take,k+s.n:drop}
            first=t[h].remove(k)[0]
            p=t[r].p
            second=p[:i]+[k]+p[i:j]+[k+s.n]+p[j:]
            check(sorted(first+second)==sorted(t[h].p+p),'identity')
            left,a=validate_move(t[h],first,{})
            right,b=validate_move(t[r],second,moved)
            check(abs(delta-left-right)<1.e-7 and drop<=s.tw[k+s.n][1],'cost')
            nums[m+'_km']+=delta
            nums[m+'_energy']+=a+b
            nums[m+'_late_saved']+=t[h].b['delays'][k+s.n]
            nums[m+'_later_pick']+=int(take>t[h].b['times'][k]+1.e-12)
            print(json.dumps(dict(**meta,mode=m,donor=h,receiver=r,k=k,first=first,second=second,take=take,
                drop=drop,original_take=t[h].b['times'][k],delta=delta,energy=a+b),separators=(',',':')),file=out)
    return dict(nums)

def main(src,out):
    freeze()
    failures=defaultdict(list)
    for r in rows(P/(src+'_iso')/'incompatible.csv'):
        if int(r['n'])==200:failures[int(r['i']),r['method'],int(r['rep'])].append((int(r['trip']),int(r['order'])))
    result=[]
    with (out/'witnesses.jsonl').open('x') as f:
        for n,i,x,arms in cases(src):
            if n!=200:break
            s=Instance(x,n)
            for (m,j),a in arms.items():
                meta=dict(i=i,method=m,rep=j)
                d=analyze(s,list(trips(n,a['actions'])),failures.pop((i,m,j),[]),meta,f)
                result.append(dict(**meta,**d))
            if i%30==0:print(i,flush=True)
    check(not failures,'unseen')
    table(out/'runs.csv',result)
    stats=[]
    for m in sorted({r['method'] for r in result}):
        g=[r for r in result if r['method']==m]
        stats.append(dict(method=m,runs=len(g),**{k:fmean(r[k] for r in g) for k in d}))
    table(out/'summary.csv',stats)

if __name__=='__main__':main(sys.argv[1],output(sys.argv[2]))
