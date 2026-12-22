from audit import *
import itertools
def oracle(s,r,ref,bound):
    n=len(s['loc'])//2
    pairs=[(r.index(v),r.index(v+n))for v in r if v<=n]
    opt=[None]*7
    def put(j,u):
        m=measure(s,path,u)
        a,b,c=round(m['total'],7),round(m['peak'],7),-m['joint']
        z={4:(c,a,b),5:(b,a,c)}.get(j,(a,b,c))
        if not opt[j] or z<opt[j]:opt[j]=z
    for path in itertools.permutations(r):
        if any(path.index(r[a])>path.index(r[b])for a,b in pairs):continue
        path=list(path)
        for mode in (0,3):
            try:q=simulate(s,path,ref,mode)
            except AssertionError:continue
            put(mode,q)
            if mode==3 and ref['co']<=q['co']:
                if all(q['time'][j]<=ref['time'][j]+1e-10 for j in path if j>n):put(1,q)
                for k in [2,4,5]:put(k,q)
                if measure(s,path,q)['peak']<=bound+1e-8:put(6,q)
    return opt
def main(out,traces):
    out.mkdir();report=[];counts=Counter()
    with gzip.open(traces/'solutions.jsonl.gz')as f:
        for tag,s,rs in allcases():
            z,runs=json.loads(next(f));assert z==list(tag)
            bound=max(a[2][5][1] for a in runs)
            for it,(r,(_,_,b,_))in enumerate(zip(rs,runs)):
                if len(r)!=8 or not any(s['node_type'][v-1]for v in r):continue
                q=check(s,r);base=measure(s,r,q)
                group='joint' if b[4][2]>b[2][2] else 'flex' if b[0][0]>b[2][0]+1e-7 else 'loss' if b[2][0]>b[3][0]+1e-7 else 'stationary'
                if counts[group]>=6:continue
                opt=oracle(s,r,q,bound)
                for j,(a,m,c,_) in enumerate(b):
                    z={4:(-c,a,m),5:(m,a,-c)}.get(j,(a,m,-c))
                    for g,h in zip(z,opt[j]):close(g,h)
                counts[group]+=1
                report.append(dict(group=group,tag=tag,trip=it,base=base['total'],A=b[0][0],C=b[2][0],D=b[3][0],jointC=b[2][2],jointF=b[4][2],tests=len(opt)))
            if len(report)==24:break
    print(counts);table(out/'brute.csv',report)
if __name__=='__main__':main(*(D/x for x in sys.argv[1:]))
