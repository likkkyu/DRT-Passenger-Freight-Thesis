"""Diagnostic only. Revisit all order sets in the published fixed-departure frontier.
Each run keeps the exact passenger trip, stop sequence, departure, latest return.
"""
from replay import *
def test(s,a,j,items,l,tol):
    ref=a.rows[j];seq=ref.seq;latest=min(ref.end,ref.start+180,360)+tol+Z
    hist={}
    def visit(w,k,u,d,p,g,pending,live,ok,down):
        if d>latest or d+3*(len(seq)-k+2*len(pending)+sum(s.g[v]>0 for v in live))>latest:return
        if k==len(seq) and not pending and not live:
            if d+s.t[u,0]<=latest:
                key=(ok,down)
                if key not in hist:hist[key]=list(w)
            return
        candidates=([seq[k]] if k<len(seq)else [])+sorted(pending)+[v+50 for v in live if s.g[v]]
        for v in candidates:
            arr=d+s.t[u,v];b=max(arr,s.w[v,0])
            if b+3>latest:continue
            good=ok;punct=down;active=live.copy()
            if v<=50:
                if len(live)>=6 or b>s.w[v,1]+tol+Z or p+s.p[v]>15 or g+s.g[v]>20:continue
                if s.p[v] and (b>a.p[v][0]+l+tol+Z or b<a.p[v][0]-tol-Z):continue
                active[v]=b
            else:
                o=v-50;pickup=active.pop(o)
                if s.p[o]:
                    if b-pickup-3>min(a.p[o][1]+l,70,s.t[o,v]+30)+tol+Z:continue
                    punct=max(down,b-a.p[o][2])
                else:good+=int(arr<=s.w[v,1]+tol+Z)
            visit(w+[v],k+int(s.p[v]!=0),v,b+3,p+s.p[v],g+s.g[v],pending-{v},active,good,punct)
    visit([],0,0,ref.start,0,0,set(items),{},0,0.)
    return hist
def main(out):
    rows=[];plans=[]
    for x in read(E/'model_consistency_20261213/gap.json'):
        i,l,tol=x['scene'],x['lim'],x['tol'];s=sample(i);a=base(s)
        options=[]
        for j,r in enumerate(x['trips']):
            opt=[]
            for entry in r['sets']:
                ids=set(entry['goods'])
                pool=test(s,a,j,ids,l,tol)
                assert pool and max(k[0]for k in pool)==entry['ontime'],(i,j,l,ids)
                for (k,delay),route in pool.items():
                    opt.append((ids,k,delay,route))
            options.append(opt)
        for down in [None,5,0]:
            best=None;max_ok=-1;winner=None
            for ls in itertools.product(*options):
                if down is not None and any(o[2]>down+tol+Z for o in ls):continue
                n=sum(len(o[0])for o in ls)
                if len(set.union(*(o[0]for o in ls)))!=n:continue
                m=sum(o[1] for o in ls)
                max_ok=max(max_ok,m)
                key=(n,m,-max(o[2]for o in ls))
                if best is None or key>best:best=key;winner=[o[3] for o in ls]
            n,m,neg=best
            if down is None:assert (n,m,max_ok)==(x['max_count'],x['ontime_at_max'],x['max_ontime'])
            q=replay(s,winner,[v.start for v in a.rows])
            assert all(v.seq==u.seq and v.end<=u.end+tol+Z for v,u in zip(q.rows,a.rows))
            assert q.excess<=tol+Z and q.n==n
            assert sum(max(v[3:])<=tol+Z for v in q.g.values())==m
            d=delta(a,q);assert min(d[:,0])>=-tol-Z and d[:,:2].max()<=l+tol+Z
            if down is not None:assert d[:,2].max()<=down+tol+Z
            assert abs(max(0,d[:,2].max())+neg)<Z
            z=dict(i=i,lim=l,tol=tol,drop='free' if down is None else down,done=n,ok=m,most_ok=max_ok,delay=-neg)
            rows.append(z);plans.append(dict(**z,routes=winner))
    write(out,'cases.csv',rows);save(out,'witnesses.json',plans);save(out,'inputs.json',files)
    print(len(rows))
if __name__=='__main__':main(fresh())
