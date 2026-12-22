"""Second clock replay. Reconstruct every stored choice from the passenger offers and coordinates."""
from flex_probe import *
from attribution import portions
def confirm(s,b,g,j,w):
    x=s.e.s
    ref=g[j]
    check(ref['original']==w['order'] and ref['times']==w['times'],'passenger archive')
    check(w['shared']==ref['shared'] and w['served']==len(b['limits']),'manifest')
    stops=set()
    for r in ref['original']:stops.update(portions(x,r))
    check(len(stops)==w['shared'],'original load')
    km=ref['orig_km']
    late={k:0. for k in stops}
    loc=[x['depot']]+x['loc']
    check(len(w['cargo'])==w['extra'] and w['extra']+len(w['order'])<=9,'trips')
    for q in w['cargo']:
        path=q['orders']
        check(len(path)>=8 and len(path)==len(set(path)),'time')
        start=(q['depart']-600)*60
        check(start>=-1.e-5,'earliest')
        v=0
        hold={}
        sec=start
        length=0.
        for o in path+[0]:
            d=math.hypot(loc[v][0]-loc[o][0],loc[v][1]-loc[o][1])
            length+=10*d
            sec+=1440*d
            if not o:break
            lo,hi=x['time_windows'][o-1]
            sec=max(sec,(lo-10)*3600)
            if o<=50:
                check(sec<=(hi-10)*3600+1.e-5 and o not in late and o in b['limits'],'order')
                hold[o]=round(20*x['demand_cargo'][o-1])
                check(len(hold)<=6 and sum(hold.values())<=20,'load')
            else:
                hold.pop(o-50)
                late[o-50]=max(0,(sec-(hi-10)*3600)/60)
                check(late[o-50]<=b['limits'][o-50]+1.e-7,'deadline')
            v=o
            sec+=180
        check(not hold and sec<=min(21600,start+10800)+1.e-5 and abs(sec/60+600-q['back'])<1.e-7,'return')
        check(abs(length-q['km'])<1.e-7,'route length')
        km+=length
    check(set(late)==set(b['limits']) and max(abs(v-w['late'][str(k)]) for k,v in late.items())<1.e-7,'contract')
    check(abs(km-w['km'])<1.e-7 and sum(t<=1e-8 for t in late.values())==w['ontime'],'metrics')
def check_all(path,match):
    a=defaultdict(list)
    for w in read(HERE/path/'solutions.json'):
        a[w['i']].append((w.get('offer',0),w['plan']))
    lookup=read(HERE/match/'options.json')
    for w in lookup.values():a[w['i']].append((w['j'],w['plan']))
    count=0
    for s,b,g,p,t in dataset():
        for r in g:validate(s,b,r,sources=r['cargo'])
        for j,w in a.pop(s.i):confirm(s,b,g,j,w);count+=1
    check(not a,'no unknown cases')
    return count
if __name__=='__main__': print('replayed',check_all(*sys.argv[1:]))
