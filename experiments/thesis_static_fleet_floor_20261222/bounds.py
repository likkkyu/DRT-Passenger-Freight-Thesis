"""No early passenger pickups. Check continuous departure-time minimax shifts by analytic bounds."""
from clocks import *
def certificate(q,d):
    xy=[X[3]['depot']]+X[3]['loc']
    t=d;v=0;clock={};last=0.
    for k in q:
        t=max(t+24*math.dist(xy[v],xy[k]),(X[3]['time_windows'][k-1][0]-10)*60)
        clock[k]=t;t+=3;v=k
    return clock
def main(out):
    old=R[3,5,4]['plan'];q=old['routes'][2]
    orig=next(t for ch in old['chains'] for j,t in ch if j==2)
    ref={k:t for k,t in zip(q,orig[1]) if (k-1)%50+1 in pax(3)}
    bests=[];all_choices=read(D/'route_a/choices.json')
    for protect in (0,1):
        options=[]
        for cand in all_choices:
            order=cand['nodes'];spec=compile_route(3,tuple(order),0.)
            L,H,_,_,tm=spec
            if protect:
                for k,t in ref.items():
                    if k<=50 and tm[k][1]<t-1e-9:L=max(L,t-tm[k][0])
            if L>H+1.e-9:continue
            # At the optimum either a boundary or a floor-to-affine crossover holds,
            # or at least two active affine errors have equal and opposite slopes.
            points=[L,H];cross=[];floors=[]
            for k,t in ref.items():
                c,b=tm[k]
                points.append(b-c);cross.append(t-c);floors.append(abs(b-t))
            points.extend(cross)
            for a in cross:
                points.extend((a+b)*.5 for b in cross)
                points.extend(a+b for b in floors)
                points.extend(a-b for b in floors)
            def check_time(d):
                t=certificate(order,d)
                return (max(abs(t[k]-ref[k]) for k in ref),d)
            err,dep=min(check_time(t) for t in points if L<=t<=H)
            cert=journey(spec,dep)
            if not protect:check(abs(err-cand['max_abs'])<EPS,'minimax')
            changes={k:cert[1][order.index(k)]-t for k,t in ref.items()}
            if protect:check(all(t>=-EPS for k,t in changes.items() if k<=50),'early')
            p=extract(3,dict(routes=[order],chains=[[(0,cert)]]),1,4,0.)
            options.append(dict(no_early=protect,nodes=order,cert=cert,changes=changes,max_abs=err,km=p['km'],late=p['late']))
        best=min(options,key=lambda a:(round(a['max_abs'],8),a['late'],a['km']))
        best['choices']=len(options);bests.append(best)
        print(protect,len(options),best['max_abs'],best['km'],best['changes'])
    save(out/'plans.json',bests)
if __name__=='__main__':main(fresh(sys.argv[1]))
