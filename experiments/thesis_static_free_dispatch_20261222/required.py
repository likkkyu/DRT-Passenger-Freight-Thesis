"""Lower bound with mandatory overlapping intervals, recomputed in seconds; verify saved bus chains."""
from flex_probe import *
def prove(x,w,assign,turn=300):
    points=[x['depot']]+x['loc']
    def dist(a,b):return 1440*math.dist(points[a],points[b])
    required=[]
    def replay(path,dep):
        t=dep;v=0
        for o in path:
            t=max(t+dist(v,o),(x['time_windows'][o-1][0]-10)*3600)
            deadline=(x['time_windows'][o-1][1]-10)*3600+60*w['late'].get(str(o-50),0.)
            check(t<=deadline+1.e-5,'late')
            t+=180;v=o
        return t+dist(v,0)
    for u in w['cargo']:
        path=u['orders']
        finish=replay(path,0.)
        # Latest departure is bounded by every node's latest service minus nonwaiting travel and service.
        elapsed=0.;latest=21600.;v=0
        for o in path:
            elapsed+=dist(v,o)
            hi=(x['time_windows'][o-1][1]-10)*3600+60*w['late'].get(str(o-50),0.)
            latest=min(latest,hi-elapsed)
            elapsed+=180;v=o
        elapsed+=dist(v,0)
        latest=min(latest,21600-elapsed)
        required.append((latest,finish+turn))
    lower,instant=max([(sum(l<=a<r-1.e-5 for l,r in required),a) for a,_ in required]+[(0,0)])
    seen=[]
    for bus in assign['buses']:
        ready=0.
        for j,dep,back in bus:
            d=(dep-600)*60
            check(d>=ready-1.e-5,'turn')
            end=replay(w['cargo'][j]['orders'],d)
            check(end<=min(21600,d+10800)+1.e-5 and abs(end-(back-600)*60)<1.e-5,'duty')
            seen.append(j);ready=end+turn
    check(sorted(seen)==list(range(w['extra'])),'all duties')
    check(lower==assign['num']==len(assign['buses']),'optimal fleet')
    return lower,instant,required
def main(out):
    opts=read(HERE/'frozen/options.json')
    schedules=read(HERE/'fleet_a/schedules.json')
    byid=defaultdict(list)
    for ix in schedules:byid[opts[ix]['i']].append(ix)
    rows=[]
    for s,*_ in dataset():
        for ix in byid[s.i]:
            w=opts[ix]['plan']
            lower,instant,required=prove(s.e.s,w,schedules[ix])
            rows.append(dict(i=s.i,id=ix,trips=w['extra'],as_dispatched=w['peak'],lower=lower,
                assigned=len(schedules[ix]['buses']),at_minutes=600+instant/60,intervals_sec=json.dumps(required)))
    check(len(rows)==len(schedules),'entries')
    table(out/'bounds.csv',rows)
    print(len(rows),sum(r['as_dispatched']>r['lower'] for r in rows))
if __name__=='__main__':main(fresh(sys.argv[1]))
