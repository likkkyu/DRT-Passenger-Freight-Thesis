"""Audit whether one pending shipment can fit in an already used passenger trip with unchanged stops/times.
Match distinct shipments to distinct trips. No retiming, time slack at existing stops only.
"""
from clocks import *
def insert(i,q,cert,k):
    x=X[i];xy=[x['depot']]+x['loc'];P=pax(i)
    d,vals,ret=cert;fixed=dict(zip(q,vals))
    for j in range(len(q)+1):
        z=q[:j]+[k]+q[j:]
        for h in range(j+1,len(q)+2):
            seq=z[:h]+[50+k]+z[h:]
            at=0;t=d;on=set();kg=0;km=0.;shared=0.;carry=0.;starts=[]
            for u in seq+[0]:
                arc=10*math.dist(xy[at],xy[u]);km+=arc
                if k in on:
                    carry+=arc
                    if P & on:shared+=arc
                arr=t+arc*2.4
                if u==0:
                    if abs(arr-ret)<=EPS:yield dict(nodes=seq,cert=[d,starts,ret],km=km,shared=shared,carry=carry)
                    break
                a,b=[(v-10)*60 for v in x['time_windows'][u-1]]
                s=max(arr,a)
                if u in fixed:
                    if abs(s-fixed[u])>EPS:break
                elif s>b+EPS:break
                starts.append(s)
                if u<=50:on.add(u)
                else:on.remove(u-50)
                kg+=round(20*x['demand_cargo'][u-1])
                if kg>20 or len(on)>6:break
                t=s+3;at=u
def solve(i,f):
    v=R[i,f,4]['plan'];strict=assign(i,v['routes'],[[j for j,_ in ch] for ch in v['chains']],0.)
    if strict is None:return None
    base=extract(i,strict,f,4,0.)
    cargo=sorted(set(v['declined'])-pax(i));positions={j:t for ch in strict['chains'] for j,t in ch}
    options={};trials=0;edges=[];full=0
    for j,q in enumerate(v['routes']):
        if not set(q)&pax(i):continue
        length=sum(10*math.dist(([X[i]['depot']]+X[i]['loc'])[u],([X[i]['depot']]+X[i]['loc'])[w]) for u,w in zip([0]+q,q+[0]))
        for k in cargo:
            trials+=(len(q)+1)*(len(q)+2)//2
            g=list(insert(i,q,positions[j],k));full+=len(g)
            if g:
                chosen=min(g,key=lambda w:w['km'])
                chosen['extra']=chosen['km']-length
                edges.append(dict(i=i,cap=f,trip=j,order=k,options=len(g),shared_choices=sum(u['shared']>0 for u in g),min_km=chosen['extra']))
                options[j,k]=chosen
    def rank(a):return (-len(a),sum(options[e]['extra'] for e in a))
    def search(todo,taken):
        if not todo:return []
        k=todo[0];g=[search(todo[1:],taken)]
        for j,u in options:
            if u==k and j not in taken:g.append([(j,u)]+search(todo[1:],taken|{j}))
        return min(g,key=rank)
    chosen=search(cargo,set())
    z=dict(routes=[list(q) for q in strict['routes']],chains=[[[j,c] for j,c in ch] for ch in strict['chains']])
    for j,k in chosen:
        r=options[j,k];z['routes'][j]=r['nodes']
        for ch in z['chains']:
            for pair0 in ch:
                if pair0[0]==j:pair0[1]=r['cert']
    post=extract(i,z,f,4,0.)
    check(set(post['c'])-set(base['c'])=={k for j,k in chosen} and post['timely']-base['timely']=={k for j,k in chosen})
    check(post['p'].keys()==base['p'].keys() and all(r[2]==post['p'][k][2] and max(abs(a-b) for l,(a,b) in enumerate(zip(r,post['p'][k])) if l!=2)<EPS for k,r in base['p'].items()))
    check(all(max(abs(a-b) for a,b in zip(c,post['c'][k]))<EPS for k,c in base['c'].items()))
    return dict(i=i,cap=f,missing=len(cargo),tests=trials,legal=full,individual=len({k for j,k in options}),matched=len(chosen),
        km=post['km']-base['km'],shared=sum(options[e]['shared']>0 for e in chosen),trips=post['trips'],vehicles=post['vehicles']),edges,dict(i=i,f=f,chosen=chosen,**z)
def main(out):
    rows=[];edges=[];solutions=[]
    for f in [5,6]:
        for i in range(32):
            r=solve(i,f)
            if i==3:check(not r);continue
            a,b,c=r;rows.append(a);edges.extend(b)
            if a['matched']:solutions.append(c)
        print(f,{k:sum(r[k] for r in rows if r['cap']==f) for k in rows[0] if k not in ('i','cap')},'cases',sum(r['matched']>0 for r in rows if r['cap']==f))
    table(out/'cases.csv',rows)
    if edges:table(out/'edges.csv',edges)
    save(out/'plans.json',solutions)
if __name__=='__main__':main(fresh(sys.argv[1]))
