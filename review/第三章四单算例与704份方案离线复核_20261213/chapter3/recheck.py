"""Recompute Tables 3-2, 3-3 and A-1 from the supplied routes. Python 3.10+."""
from pathlib import Path
import sys, json, gzip, math, csv, runpy
from itertools import permutations
from statistics import fmean
from decimal import Decimal, ROUND_HALF_UP
from copy import deepcopy
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
if not __debug__:raise RuntimeError('请关闭 -O 优化后重试')
from road_route_engine import RoadRouteEngine
from dynamic_suffix import depot_available_time
def read(f):return json.loads((root/f).read_text(encoding='utf8'))
cfg=read('settings.json')
c=cfg['config']
word=read('word.json')
def engine(s,k=9):return RoadRouteEngine(s,c,cfg['profile'],vehicles=k)
def avg(v):return fmean(v)
def quantile(arr,p):
    v=sorted(arr)
    h=p*(len(v)-1)
    lower=math.floor(h)
    return v[lower]+(h-lower)*(v[math.ceil(h)]-v[lower])
def printnum(x,n):
    return str(Decimal(str(round(x,10))).quantize(Decimal(1).scaleb(-n),rounding=ROUND_HALF_UP))
def four():
    # Test the scalar static evaluator independently of the en-route verifier.
    m=[[0 if i==j else 4/60 for j in range(9)] for i in range(9)]
    s=dict(loc=[[0,0]]*8,road_travel_time_matrix_hours=m,
           road_distance_matrix_km=[[25*t for t in row] for row in m],
           time_windows=[[10,16]for _ in range(8)],node_type=[1,0,1,0]*2,
           demand_passenger=[1/15,0,1/15,0,-1/15,0,-1/15,0],
           demand_cargo=[0,1/20,0,1/20,0,-1/20,0,-1/20])
    base=engine(s,1)
    r=(1,5,2,6,3,7,4,8)
    assert base.cost([r])['completed']==4
    n=0
    for a in permutations(range(1,9)):
        ok=all(a.index(i)<a.index(i+4) for i in range(1,5)) and all(7*(a.index(i+4)-a.index(i)-1)<=30 for i in (1,3))
        assert ok==(base.cost([a]) is not None)
        n+=ok
    assert n==1992
    print('静态逐序检查 40320/40320，合格',n)
    h=0;last=0;lp=lc=0;rows=[]
    def clock(x):return f'{10+x//60:02}:{x%60:02}'
    for v in r:
        h+=round(m[last][v]*60)
        lp+=round(s['demand_passenger'][v-1]*15)
        lc+=round(s['demand_cargo'][v-1]*20)
        rows.append(list(map(str,[v,clock(h),clock(h+3),lp,lc])))
        h+=3;last=v
    h+=round(m[last][0]*60)
    assert rows==word['A-1'][1:] and h==60 and lp==lc==0
    print('表 A-1 八站记录与 Word 一致')
    for row in rows:print(' '.join(row))
    def window(index,start,end):
        q=deepcopy(s);q['time_windows'][index-1]=[10+start/60,10+end/60]
        return engine(q).route(r)
    def back(minutes):
        q=deepcopy(s);q['road_travel_time_matrix_hours'][8][0]=minutes/60
        q['road_distance_matrix_km'][8][0]=25*minutes/60
        return engine(q).cost([r])
    assert base.route((5,1,*r[2:])) is None and base.route(r[:-1]) is None
    assert base.route(r[:-2]) and not base.cost([r[:-2]])
    for field,index in [('demand_passenger',0),('demand_cargo',1)]:
        q=deepcopy(s);q[field][index]=1.01;q[field][index+4]=-1.01
        assert engine(q).route(r) is None
    assert window(1,0,3) is None and window(1,0,4)
    assert window(2,0,17) is None and window(2,0,18)
    assert abs(window(5,0,6)['passenger_minutes']-5)<1e-8
    assert abs(window(6,0,20)['cargo_minutes']-5)<1e-8
    assert window(5,41,360) and window(5,48,360) is None
    assert back(124) and back(125) is None
    assert window(1,304,360) and window(1,305,360) is None
    assert 64<depot_available_time(h,5)==65
    # A second individually feasible four-order trip duplicates order 1 only.
    q=deepcopy(s);q['loc']=[[0,0]]*14
    for key in ('node_type','time_windows','demand_passenger','demand_cargo'):
        v=s[key];q[key]=v[:4]+v[1:4]+v[4:]+v[5:]
    q['road_travel_time_matrix_hours']=[[0 if i==j else 4/60 for j in range(15)] for i in range(15)]
    q['road_distance_matrix_km']=[[25*x for x in row]for row in q['road_travel_time_matrix_hours']]
    two=engine(q,2)
    a,b=(1,8,2,9,3,10,4,11),(1,8,5,12,6,13,7,14)
    assert two.cost([a]) and two.cost([b]) and not two.cost([a,b])
    print('先取后送、漏送、三单门槛、分舱超载、取点硬窗、送点软窗、在途上限、180/181 分钟、闭场、周转与跨车重复均通过')
    print('动态枚举和反例（后三个报错为预期拒绝）')
    runpy.run_path(str(root/'tiny.py'))
def evaluate(data,kind,number):
    n=50
    times=[[0.]*101 for _ in range(101)];dist=deepcopy(times);known=set()
    for i,j,km,hr in data['arcs']:
        known.add((i,j));times[i][j]=hr;dist[i][j]=km
    e=engine(dict(data,loc=[[0,0]]*100,road_travel_time_matrix_hours=times,road_distance_matrix_km=dist))
    assert all((i,i+n) in known for i in range(1,n+1))
    out={}; maxdiff=0;late=[]
    for arm,stage,rs,ref in data['records']:
        assert (arm,stage) not in out
        for r in rs:
            assert set(zip([0]+r,r+[0]))<=known
        calc=e.cost(rs)
        assert calc and calc.keys()==ref.keys(),(kind,number,arm,stage)
        for key in calc:
            err=abs(calc[key]-ref[key]);maxdiff=max(maxdiff,err)
            assert err<1e-6,(kind,number,arm,stage,key,err)
        pax={};opened={}
        for r in rs:
            if not r:continue
            u=0;clock=max(10,data['time_windows'][r[0]-1][0]-times[0][r[0]])
            for v in r:
                l,h=data['time_windows'][v-1]
                start=max(clock+times[u][v],l)
                if v<=n:
                    if start>h+1e-10:late.append((number,arm,stage,v,'客' if data['node_type'][v-1] else '货',(start-h)*60))
                    opened[v]=((start-l)*60,start+c['SERVICE_TIME'])
                else:
                    delay,depart=opened.pop(v-n)
                    if data['node_type'][v-1]==1:pax[v-n]=(delay,(start-depart)*60)
                clock=start+c['SERVICE_TIME'];u=v
            assert not opened
        w=[p[0] for p in pax.values()]
        out[arm,stage]=(calc['completed'],calc['objective'],avg(w),quantile(w,.9),avg(v[1] for v in pax.values()),pax)
    return out,maxdiff,late
def check_tables():
    assert c==cfg['road']
    data=json.loads(gzip.decompress((root/'records.json.gz').read_bytes()))
    keys={'3-2':[['nearest_1234'],['insertion'],['trained_1234','trained_4321','trained_8765']],
          '3-3':[['1234','4321','8765'],['deadline'],['passenger'],['slack']]}
    for kind,methods in keys.items():
        scenes=[];delta=[];deviations=[];errs=[]
        for i,x in enumerate(data[kind]):
            row,err,bad=evaluate(x,kind,i+(kind=='3-3'))
            assert set(row)=={(m,s) for group in methods for m in group for s in ['initial','final']}
            scenes.append(row);errs.append(err);deviations.extend(bad)
            if kind=='3-3':
                paired=[];b=row['deadline','final'][-1]
                for m in methods[0]:
                    a=row[m,'final'][-1];common=set(a)&set(b)
                    paired.append(avg(a[j][0]-b[j][0] for j in common))
                delta.append(avg(paired))
        assert len(scenes)==32
        print(kind,'路线方案记录',sum(len(x) for x in scenes),'最大指标绝对差',format(max(errs),'.3g'))
        print('取点开工晚于上界的记录',deviations)
        for group,target in zip(methods,word[kind][1:],strict=True):
            def value(k,stage='final'):
                return avg(avg(r[m,stage][k] for m in group) for r in scenes)
            if kind=='3-2':
                values=[value(0,'initial')*2,value(1,'initial'),value(0)*2,value(1)]
            else:values=[value(k) for k in [0,2,3,4]]
            row=[printnum(x,3 if kind=='3-3' and i==0 else 2)for i,x in enumerate(values)]
            print(target[0],*row)
            assert target[1:]==row,(target,row)
        if delta:
            b=(root/'bootstrap.bin').read_bytes()
            assert len(b)==cfg['draws']*32 and max(b)<32
            u=[avg(delta[j] for j in b[k:k+32]) for k in range(0,len(b),32)]
            a=[printnum(x,2) for x in [avg(delta),quantile(u,.025),quantile(u,.975)]]
            assert a==['-1.07','-2.38','0.24'],a
            print('表 3-3 共同客单配对差及 95% 区间（分钟）',*a)
            priority(scenes,b)
def priority(scenes,b):
    pairs=[]; counts=[0,0,0];both=[];worst=[];records=[]
    for index,r in enumerate(scenes,1):
        a=r['passenger','final'][-1]
        q=r['slack','final'][-1]
        assert a.keys()==q.keys()
        diffs=[]
        for i in sorted(a):
            d=a[i][0]-q[i][0];v=a[i][1]-q[i][1]
            counts[0 if d<-.006 else 2 if d>.006 else 1]+=1
            diffs.append((d,v))
            worst.append((d,index,i))
            both.append((d,v))
            records.append([index,i,*a[i],*q[i],d,v])
        pairs.append([avg(x[j] for x in diffs)for j in range(2)])
    assert counts==[428,133,391] and len(records)==952
    assert sum(d>5 for d,v in both)==sum(d>5.006 for d,v in both)==328
    assert all(len(r[k,'final'][-1])>0 and r[k,'final'][0]==50 for k in ['passenger','slack'] for r in scenes)
    if '--csv' in sys.argv:
        with (root/'paired.csv').open('x',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f)
            w.writerow(['场景','客单','乘客优先上车延后','乘客优先在途','余量优先上车延后','余量优先在途','上车差','在途差'])
            w.writerows(records)
    print('乘客优先减时间余量优先，早、近似相同、晚',counts,'合计',len(both))
    print('最晚',max(worst),'最早',min(worst))
    for col in range(2):
        arr=[x[col]for x in pairs]
        z=[avg(arr[j]for j in b[k:k+32]) for k in range(0,len(b),32)]
        if not col:assert [printnum(x,2) for x in [avg(arr),quantile(z,.025),quantile(z,.975)]]==['-1.97','-3.98','0.04']
        print('上车延后' if not col else '在途时间',avg(arr),quantile(z,.025),quantile(z,.975),'负差场景数',sum(x<0 for x in arr),'全客单加权差',avg(x[col] for x in both))
    print('超 5 分钟',sum(d>5+.006 for d,v in both),sum(d< -5-.006 for d,v in both))

if __name__=='__main__':
    four()
    check_tables()
    print('PASS')
