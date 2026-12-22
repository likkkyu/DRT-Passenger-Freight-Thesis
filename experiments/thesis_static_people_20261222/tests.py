"""Small brute-force cross-check of enumeration. Include successful and null cases."""
from verify import *
from order import Tour
from itertools import permutations
def main(out):
    out.mkdir();examples=[];seen=Counter()
    for s,runs in source():
        n=len(s['loc'])//2
        if n!=25:break
        for key,routes in runs.items():
            for j,r in enumerate(routes):
                if len(r)!=8:continue
                sol=Tour(s,r).optimize()
                kind=tuple(int(z is not None)for z in sol['chosen'])
                if seen[kind]>=8:continue
                seen[kind]+=1
                base=check(s,r)
                opt=[base['ride']]*2
                pick=lambda p:[u for u in p if u<=n]
                passenger=lambda p:[u for u in p if s['node_type'][u-1]]
                ctr=0
                for tail in permutations(r[1:]):
                    v=[r[0],*tail]
                    if pick(v)!=pick(r) or any(v.index(x)>v.index(x+n)for x in pick(r)):continue
                    ctr+=1
                    try:
                        b=check(s,v,base)
                    except AssertionError:continue
                    opt[1]=min(opt[1],b['ride'])
                    if passenger(v)==passenger(r):opt[0]=min(opt[0],b['ride'])
                for k in range(2):close(opt[k],sol['best'][k][0])
                examples.append(dict(n=n,i=key[1],m=key[2],j=key[3],trip=j,perms=ctr,base=base['ride'],fixed=opt[0],free=opt[1]))
        if len(examples)==24:break
    assert len(examples)==24 and set(seen.values())=={8}
    table(out/'comparison.csv',examples)
    print('matched',len(examples),seen)
if __name__=='__main__':main(P/sys.argv[1])
