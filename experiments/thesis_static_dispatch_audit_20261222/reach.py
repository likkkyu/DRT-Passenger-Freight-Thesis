"""Is a strictly smaller number of extra trips expressible by the archived policy?
Test one representative per original-trips cargo ID set. Never invoke a network."""
from gates import *
from collections import Counter
from functools import lru_cache

def merge(s):
    # Feasibility, fulfillment IDs and appended trips depend only on these IDs.
    # For each set retain plans with lowest actual time disturbance.
    states={frozenset():(0.,())}
    for j,group in enumerate(s.b['groups']):
        options=[]
        for r in group:
            t=s.profile(r,j)
            options.append((s.goods.intersection(r),max(0.,t['delay']),tuple(r)))
        next_states={}
        for used,(d,path) in states.items():
            for g,delay,r in options:
                if used.isdisjoint(g):
                    key=used|g
                    v=max(d,delay),path+(r,)
                    if key not in next_states or v<next_states[key]:
                        next_states[key]=v
        states=next_states
    return states

def candidates(s,used):
    choices={}
    for r in s.b['extra']:
        z=tuple(v for v in r if (v-1)%50+1 not in used)
        if len(z)>=8 and s.e.route(z) is not None:
            choices[z]=s.goods.intersection(z)
    return tuple(choices.items())

def analyze(s):
    states=merge(s)
    stats=Counter()
    cache={}
    def choices(used):
        if used not in cache:
            cache[used]=candidates(s,used)
        return cache[used]

    @lru_cache(None)
    def clean(z):
        return s.due.isdisjoint(timeline(s.e,z)[1])

    def walk(used,extra):
        # A target stop with fewer than K can never hit the fleet cap.
        # All accepted shared cargo is on time. Subsequent insertions cannot
        # make an already-late delivery earlier in this metric network.
        more=choices(used)
        if extra or s.must<=used:
            stats['prefix']+=1
            mode='forced' if not more else 'optional'
            stats[mode]+=1
            if s.must<=used:
                stats[mode+'_covered']+=1
        if len(extra)+1<s.K:
            for r,g in more:
                if clean(r):
                    walk(used|g,extra+(r,))

    ok=0
    for g,(delay,shared) in sorted(states.items(),key=lambda p:-len(p[0])):
        if len(g)<s.H:
            continue
        ok+=1
        walk(g,())
    return dict(i=s.i,K=s.K,goods=len(s.goods),required=len(s.must),due=len(s.due),
        reference_shared=s.H,maximum_shared=max(map(len,states)),full_sets=len(states),eligible_sets=ok,
        **{k:stats[k] for k in ['prefix','forced','optional','forced_covered','optional_covered']})

def main(out):
    results=[]
    for i,b,e in load():
        data=analyze(Case(i,b,e))
        results.append(data)
        if i%8==7: print(i,data,flush=True)
    table(out/'cases.csv',results)
    print({k:sum(r[k] for r in results) for k in results[0] if k!='i'})

if __name__=='__main__':
    main(folder(sys.argv[1]))
