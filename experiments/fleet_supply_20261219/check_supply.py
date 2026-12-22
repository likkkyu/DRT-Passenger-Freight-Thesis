"""固定车辆供给与承货四臂回放的独立审计。从项目根目录运行，仅依赖标准库。

python3 -B experiments/fleet_supply_20261219/check_supply.py --csv 新路径.csv.gz --pairs 新路径.csv.gz
可选 --inputs 仅检查名义计划，--partial 处理现有完整日志，--compare 与逐次汇总核对。
不导入仿真代码。基于车次重编输入与归档的客运站序，从时间窗、距离、路时拟合、
请求发布和交通种子独立重建时刻、车辆接续、承诺、被接受的候选及实际事件。
不穷举被拒候选，不主张重新证明减班选线的全局最优性。
"""
import argparse
import csv
import gzip
import hashlib
import json
import math
import random
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from statistics import mean

EXP = Path("experiments")
PLAN = EXP / "sz_replan_20261212"
RAW = EXP / "fleet_supply_20261219" / "raw"
TOL = 0.006
EPS = 1e-6
if not __debug__:
    raise RuntimeError("复核须启用 assert，请勿使用 python -O。")


def eq(a,b):
    assert abs(a-b) < EPS, (a,b)


def oid(v):
    assert 1 <= v <= 100
    return (v-1)%50+1


def capacity(live,w):
    assert len(live)<=6
    assert 0<=sum(w[o][2] for o in live)<=15
    assert 0<=sum(w[o][3] for o in live)<=20


def peak(deps,rets):
    return max(sum(u<=t<v+5 for u,v in zip(deps,rets)) for t in deps)


@lru_cache(maxsize=1)
def scenarios():
    """读取所用线路的原始数值，沿用已归档的 B1 站序，独自推导全部时钟。"""
    affine = json.loads((EXP/"sz_time_20261212"/"affine.json").read_text())
    c,s = affine["full"]
    lo,hi = affine["coverage"]
    refs = {item["scene"]:item["ref"] for item in json.loads((PLAN/"plans.json").read_text())
            if item["arm"]=="buffer"}
    data = {}
    with (PLAN/"input.txt").open() as fp:
        for header in fp:
            scene,n = map(int,header.split())
            original = []
            for _ in range(n):
                size,*ids = map(int,next(fp).split())
                assert len(ids)==size
                original.extend(ids)
            dist,reg,old,w = ([[float(a) for a in next(fp).split()] for _ in range(101)]
                              for _ in range(4))
            assert all(len(r)==101 for M in (dist,reg,old) for r in M)
            assert all(len(r)==5 for r in w)
            for u,row in enumerate(dist):
                for v,km in enumerate(row):
                    # 先核对保存的路时，再用距离与标定式重构。
                    tau = km*(s+c/max(lo,min(hi,km)))
                    eq(reg[u][v],tau)
                    reg[u][v] = tau
            for v in range(1,51):
                eq(w[v][4], min(70,old[v][v+50]+30))
                assert (w[v][2]>0)!=(w[v][3]>0)
                assert w[v][2:4]==[-q for q in w[v+50][2:4]]
            ref = refs[scene]
            assert n==len(ref)
            assert sorted(original)==sorted(v for route in ref for v in route)
            assert len(set(original))==len(original)
            dep,ret,first,where = [],[],{},{}
            for k,route in enumerate(ref):
                assert len(route)>=8 and len(route)%2==0
                t = max(0,w[route[0]][0]-reg[0][route[0]])
                dep.append(t)
                live = {}
                u = 0
                for v in route:
                    arr = t+reg[u][v]
                    start = max(arr,w[v][0])
                    o = oid(v)
                    assert w[o][2]>0
                    if v<=50:
                        assert start<=w[o][1]+TOL+EPS and o not in first
                        first[o] = [start,None]
                        where[o] = k
                        live[o] = start+3
                    else:
                        assert start-live.pop(o)<=w[o][4]+TOL+EPS
                        first[o][1] = arr
                    capacity(live,w)
                    t,u = start+3,v
                ret.append(t+reg[u][0])
                assert not live and ret[-1]<=min(360,dep[k]+180)+TOL+EPS
            # 先以名义出场时刻排序，再将各趟指派给最早可用的车，不改变车次号。
            prev,unit,succ = [-1]*n,[-1]*n,[-1]*n
            available = []
            for k in sorted(range(n),key=lambda k:(dep[k],k)):
                eligible = [a for a in available if a[0]<=dep[k]+1e-8]
                if eligible:
                    _,car,p = min(eligible)
                    prev[k],succ[p] = p,k
                else:
                    car = len(available)
                    available.append(None)
                unit[k] = car
                available[car] = (ret[k]+5,car,k)
            assert len(available)==peak(dep,ret)
            rng = random.Random(26121200+scene+7731)
            for col in (2,3):
                order = [o for o in range(1,51) if w[o][col]>0]
                rng.shuffle(order)
            release = {o:0. for o in first}
            for o in range(1,51):
                q = rng.random()
                if not w[o][3]:
                    continue
                cap = min(150.,w[o][1]-.001)
                lead = min(60.,cap)+q*(cap-min(60.,cap))
                release[o] = max(.001,w[o][1]-lead)
            data[scene] = (dist,reg,w,ref,dep,ret,first,where,prev,unit,succ,release)
    assert len(data)==32 and sum(len(z[3]) for z in data.values())==171
    assert sum(len(z[6]) for z in data.values())==958
    assert sum(len(z[-1])-len(z[6]) for z in data.values())==629
    return data


@lru_cache(maxsize=120000)
def normal(key):
    b = hashlib.sha256(json.dumps(key,separators=(',',':')).encode()).digest()
    a,c = ((int.from_bytes(b[i:i+8],"big")+.5)/2**64 for i in (0,8))
    return math.sqrt(-2*math.log(a))*math.cos(math.tau*c)


def multiplier(scene,j,t,u,v,k,step):
    # 两个随机数仍以原车次标识。实际进入时段可能因接续而改变。
    block = math.floor(t/30)
    key = (26121100+scene,j)
    common = normal(key+("block",block))
    individual = normal(key+("leg",block,u,v,k,k,step))
    var = math.log1p(.2**2)
    return math.exp((common+individual)*math.sqrt(var/2)-var/2)


OLD = EXP/"fleet_chain_20261219"
SUPPLY = EXP/"trip_supply_20261213"
LABELS = ("A","B","C","D")


def route_check(z,item):
    d,m,w,rs,dep,ret,first,where,prev,unit,succ,release = z
    rem = item["remove"]
    ids = [k for k in range(len(rs)) if k!=rem]
    routes = item["routes"]
    assert item["delta"]==5 and len(routes)==len(ids)
    affected = {o for o in rs[rem] if o<=50}
    missing = set(item["unserved"])
    assert missing<=affected and len(missing)==item["miss"] and len(affected)==item["affected"]
    assert len(affected-missing)==item["moved"]
    arrivals = {}
    owners = {}
    transfers = set()
    ends = []
    total_km = 0.
    for k,(old,r) in enumerate(zip(ids,routes)):
        assert len(r)>=8 and len(r)%2==0 and r[0]==rs[old][0]
        assert [v for v in r if oid(v) not in affected]==rs[old]
        u = 0
        live = {}
        t = dep[old]
        eq(t,max(0.,first[r[0]][0]-m[0][r[0]]))
        for v in r:
            arrival=t+m[u][v]
            total_km+=d[u][v]
            start=max(arrival,first[v][0] if v<=50 else w[v][0])
            assert start>=w[v][0]-EPS
            if v<=50:
                assert v not in owners and v not in missing and v in first
                assert start<=min(w[v][1],first[v][0]+5)+TOL+EPS
                owners[v]=k
                if v in affected:
                    transfers.add(v)
                live[v]=start+3
            else:
                o=v-50
                assert start-live.pop(o)<=w[o][4]+TOL+EPS and o not in arrivals
                arrivals[o]=arrival
            capacity(live,w)
            u,t=v,start+3
        assert not live
        total_km+=d[u][0]
        ends.append(t+m[u][0])
        assert ends[-1]<=min(360.,dep[old]+180.)+TOL+EPS
    assert transfers==affected-missing and set(owners)==set(first)-missing==set(arrivals)
    eq(total_km,item["km"])
    # 转接后上车通知时刻按全量 B1 保留，送达预计时刻取该减班计划提交的初值。
    target={o:(first[o][0],arrivals[o]) for o in owners}
    revised_release={o:t for o,t in release.items() if o not in missing}
    return ids, routes, [dep[k] for k in ids], ends, target, owners, revised_release


def make_chains(dep,ret,fleet):
    n=len(dep)
    prev,unit,succ=[-1]*n,[-1]*n,[-1]*n
    slots=[(0.,j,-1) for j in range(fleet)]
    for k in sorted(range(n),key=lambda j:(dep[j],j)):
        available,car,p=min(slots)
        assert available<=dep[k]+EPS
        if p>=0:
            prev[k],succ[p]=p,k
        unit[k]=car
        slots[car]=(ret[k]+5.,car,k)
    assert peak(dep,ret)<=len(set(unit))<=fleet
    return prev,unit,succ


@lru_cache(maxsize=1)
def schedules():
    choices=defaultdict(list)
    alternatives=json.loads((SUPPLY/"alternatives.json").read_text())
    for item in alternatives:
        if item["delta"]==5:
            choices[item["scene"]].append(item)
    sc=scenarios()
    assert set(choices)==set(sc)
    out={}
    for i,z in sc.items():
        d,m,w,ref,dep,ret,first,owner,prev,unit,succ,rel=z
        ids=list(range(len(ref)))
        assert sorted(v["remove"] for v in choices[i])==ids
        assert make_chains(dep,ret,len(set(unit)))==(prev,unit,succ)
        out[i,True]=(*z,ids)
        plans={v["remove"]:route_check(z,v) for v in choices[i]}
        selected=min(choices[i],key=lambda q:(q["miss"],q["km"],q["remove"]))
        assert [a for a in choices[i] if a["main"]]==[selected]
        ids,rs,ds,es,target,owners,releases=plans[selected["remove"]]
        pred,uid,nxt=make_chains(ds,es,len(set(unit)))
        assert len(set(uid))<=len(set(unit))
        out[i,False]=(d,m,w,rs,ds,es,target,owners,pred,uid,nxt,releases,ids)
    for full,n,pax,cars in [(True,171,958,161),(False,139,815,138)]:
        rows=[out[i,full] for i in sc]
        assert sum(len(z[3]) for z in rows)==n and sum(len(z[6]) for z in rows)==pax
        assert sum(len(set(z[9])) for z in rows)==cars
        assert sum(len(z[-2])-len(z[6]) for z in rows)==629
    assert [i for i in sc if max(out[i,False][8])>=0]==[77]
    return out


def audit(x):
    i,j,a,r,g = (x[key] for key in ("i","rep","arm","reserve","guard"))
    label=x["label"]
    assert label in LABELS and isinstance(g,bool) and 0<=j<30
    full=label in ("A","B")
    assert (a,r,g)==(("B1",0,False) if label in ("A","C") else ("B3",20,True))
    assert x["lead"]==0 and x["limit"]==1500 and x["cv"]==.2
    counts = x["counts"]
    assert counts and all(isinstance(z,int) and 0<=z<=1500 for z in counts)
    dist,m,w,ref,dep,ret,first,owner,prev,unit,succ,release,ids=schedules()[i,full]
    fleet=len(set(scenarios()[i][9]))
    assert x["fleet"]==fleet and list(x["ids"])==ids
    assert list(x["prev"])==prev and list(x["unit"])==unit
    promised = {int(o):v for o,v in x["promises"].items()}
    assert len(promised)==len(x["promises"])
    choices = {b[1]:b for b in x["choices"]}
    assert len(choices)==len(x["choices"])

    def earliest(v):
        return max(w[v][0],first[v][0]) if v in first else w[v][0]

    def commitment(v,t,k,pick,drop):
        p = promised[v]
        assert p["vehicle"]==k and p["trip"]==k
        eq(p["accept_time"],t)
        eq(p["pickup_start"],pick)
        eq(p["delivery_arrival"],drop)

    def witness(o,k,t,z):
        """按承货决策时可知的当前冻结站完成时刻和其后名义路时，复算候选。"""
        at,order,trip,old,route,starts,finish = choices[o]
        eq(t,at)
        old,route = list(old),list(route)
        assert k==trip and order==o and z["remaining"]==old
        assert sorted(route)==sorted(old+[o,o+50]) and len(route)==len(starts)
        base = [v for v in route if oid(v)!=o]
        if base!=old:
            assert a=="B3" and any(
                [v for v in old if oid(v)!=b]==[v for v in base if oid(v)!=b]
                for b in old if b<=50 and b+50 in old)
        live = dict(z["live"])
        u,clock = z["u"],z["next"]
        assert clock+EPS>=t and not z["returning"]
        if z["locked"]:
            if u<=50:
                live[u] = clock
            else:
                live.pop(u-50)
            capacity(live,w)
        pick = drop = None
        for v,st in zip(route,starts):
            arr = clock+m[u][v]
            st0 = max(arr,earliest(v))
            eq(st,st0)
            if v<=50:
                assert v not in live and st0<=w[v][1]+TOL+EPS
                if v in first:
                    assert st0<=first[v][0]+5+TOL+EPS
                live[v] = st0+3
                if v==o:
                    pick = st0
            else:
                t0 = live.pop(v-50)
                if v-50 in first:
                    assert st0-t0<=w[v-50][4]+TOL+EPS
                if v==o+50:
                    drop = arr
            capacity(live,w)
            clock,u = st0+3,v
        assert not live
        planned = clock+m[u][0]
        eq(planned,finish)
        assert planned+r<=min(360,z["start"]+180)+TOL+EPS
        if g and succ[k]>=0:
            assert planned+5<=dep[succ[k]]+TOL+EPS
        commitment(o,t,k,pick,drop)
        z["remaining"] = route
        return int(base!=old),int([v for v in base if oid(v) in first]!=[v for v in old if oid(v) in first])

    released,rejected,accepted,completed = set(),set(),{},set()
    tours,services,last_car = {},{},{}
    n = len(ref)
    started,returned = [None]*n,[None]*n
    distance = 0.
    legs = moves = moved = 0
    last = -1.
    for seq,e in enumerate(x["log"]):
        kind,t = e["event"],e["time"]
        assert e["sequence"]==seq and t>=last-EPS and 0<=t<math.inf
        last = t
        k = e.get("trip")
        if k is not None:
            assert e["vehicle"]==k and 0<=k<n
        o = e.get("order")
        if kind=="release":
            assert o in release and o not in released
            eq(t,release[o])
            released.add(o)
        elif kind in ("accept","reject"):
            assert o in released and o not in rejected and o not in accepted
            deadline = 0 if o in first else min(release[o]+45,w[o][1])
            assert release[o]-EPS<=t<=deadline+EPS
            if kind=="reject":
                assert o not in first
                eq(t,deadline)
                rejected.add(o)
            else:
                if o in first:
                    assert e["initial"] and owner[o]==k
                    commitment(o,0,k,*first[o])
                else:
                    assert not e["initial"] and a!="B1" and t+EPS>=(release[o]+deadline)/2
                    assert k in tours and returned[k] is None
                    mv,pm = witness(o,k,t,tours[k])
                    moves += mv
                    moved += pm
                accepted[o] = k
        elif kind=="trip_start":
            assert k not in tours and all(accepted[oid(v)]==k for v in ref[k])
            p = prev[k]
            assert last_car.get(unit[k],-1)==p
            if p>=0:
                assert returned[p] is not None and t+EPS>=returned[p]+5
                eq(t,max(dep[k],returned[p]+5))
            else:
                eq(t,dep[k])
            last_car[unit[k]] = k
            started[k] = t
            tours[k] = dict(start=t,u=0,next=t,remaining=ref[k].copy(),live={},step=0,
                            locked=False,returning=False)
        elif kind in ("leg_start","return_leg_start"):
            z = tours[k]
            assert not z["locked"] and not z["returning"] and returned[k] is None
            eq(t,z["next"])
            u,v = z["u"],e.get("target",0)
            assert e["source"]==u and (kind=="leg_start")==bool(v)
            if v:
                assert z["remaining"].pop(0)==v and accepted[oid(v)]==k
            else:
                assert not z["remaining"] and not z["live"]
            mult = multiplier(i,j,t,u,v,ids[k],z["step"])
            dt = m[u][v]*mult
            eq(e["nominal_travel"],m[u][v])
            eq(e["actual_travel"],dt)
            eq(e["traffic_multiplier"],mult)
            assert e["traffic_block"]==math.floor(t/30) and e["traffic_traversal"]==z["step"]
            eq(e["arrival" if v else "returned"],t+dt)
            start = max(t+dt,earliest(v)) if v else t+dt
            z.update(u=v,step=z["step"]+1,locked=True,returning=(v==0),
                     arrival=t+dt,next=start+3 if v else start)
            legs += 1
            distance += dist[u][v]
        elif kind=="service":
            z = tours[k]
            v = e["node"]
            assert z["locked"] and v==z["u"] and v and v not in services
            eq(e["arrival"],z["arrival"])
            eq(e["start"],max(z["arrival"],earliest(v)))
            eq(e["finish"],t)
            eq(t,z["next"])
            eq(t,e["start"]+3)
            if v<=50:
                assert v not in z["live"]
                z["live"][v] = t
            else:
                z["live"].pop(v-50)
            capacity(z["live"],w)
            services[v] = (e["arrival"],e["start"],t)
            z["locked"] = False
        elif kind=="return":
            z = tours[k]
            assert not z["live"] and z["locked"] and z["returning"] and returned[k] is None
            eq(t,z["next"])
            returned[k] = t
        else:
            assert kind=="turnaround_complete" and k not in completed
            eq(t,returned[k]+5)
            completed.add(k)
    assert len(completed)==len(tours)==n and len(services)==len(accepted)*2
    assert set(promised)==set(accepted)==set(first)|set(choices)
    assert released==set(release)==set(accepted)|rejected
    assert peak(started,returned)<=len(set(unit))
    details = {}
    ride = []
    cargo = both = pickup = excess = either = own5 = paxok = 0
    for o,k in accepted.items():
        _,up,board = services[o]
        drop,down,finish = services[o+50]
        close = finish<=360+TOL
        ontime = up<=w[o][1]+TOL
        ok = close and ontime and drop<=w[o+50][1]+TOL
        if o in first:
            dt = down-board
            ride.append(dt)
            bad = dt>w[o][4]+TOL
            shift = up-first[o][0]
            assert shift>=-EPS
            late = shift>5+TOL
            met = bool(ok and not bad and not late)
            pickup += not ontime
            excess += bad
            either += not ontime or bad
            own5 += late
            paxok += met
            details[o] = dict(trip=k,pick=up,promise=first[o][0],ride=dt,ok=met,late=late)
        else:
            cargo += close
            both += ok
    intervals = [v-u for u,v in zip(started,returned)]
    delays = [max(0.,v-u) for u,v in zip(dep,started)]
    trips = [dict(trip=k,unit=unit[k],prev=prev[k],departure=started[k],
                  scheduled=dep[k],delay=delays[k],returned=returned[k]) for k in range(n)]
    row = dict(scene=i,rep=j,label=label,cv=.2,arm=a,reserve=r,guard=g,lead=0,pax=len(first),
               trip=n,demand=len(release)-len(first),accepted=len(choices),cargo=cargo,both=both,
               pickup=pickup,ride=excess,either=either,own5=own5,early=0,paxok=paxok,
               km=distance,duration=sum(intervals),overtime=sum(y>180+TOL for y in intervals),
               late_return=sum(y>360+TOL for y in returned),moves=moves,passmoves=moved,
               events=len(x["log"]),legs=legs,tries=sum(counts),caps=counts.count(1500),
               fleet=fleet,active_fleet=len(set(unit)),connections=sum(p>=0 for p in prev),
               depart_late=sum(y>TOL for y in delays),depart_delay=sum(delays),
               depart_5=sum(y>5+TOL for y in delays))
    base_n=len(scenarios()[i][6])
    charge=distance+13.4*row["overtime"]
    row.update(base_n=base_n,unserved=base_n-len(first),inactive_fleet=fleet-len(set(unit)),
               subok=sum(h["ok"] for h in details.values() if prev[h["trip"]]>=0),
               cost=charge,pay=8*cargo-charge,dual=8*both-charge,
               pay10=8*cargo-charge-row["duration"]/6)
    return row,ride,details,trips


def verify(x):
    row,ride,_,_ = audit(x)
    return row,ride


def rows_csv(path):
    with (gzip.open(path,"rt",encoding="utf-8-sig") if str(path).endswith(".gz") else path.open(encoding="utf-8-sig")) as f:
        yield from csv.DictReader(f)


def compare(row,old,fields):
    for k in fields:
        if k not in old:
            continue
        try:
            eq(float(row[k]),float(old[k]))
        except (ValueError,AssertionError) as err:
            raise AssertionError((row["scene"],row["rep"],row["label"],k,row[k],old[k])) from err


def write_csv(path,rows):
    with (gzip.open(path,"xt") if str(path).endswith(".gz") else path.open("x")) as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def contrast(group):
    A,B,C,D=(group[label][0] for label in LABELS)
    assert len({(r["scene"],r["rep"],r["base_n"],r["demand"],r["fleet"]) for r in (A,B,C,D)})==1
    assert A["trip"]==B["trip"]==C["trip"]+1==D["trip"]+1
    assert A["pax"]==B["pax"]==C["pax"]+C["unserved"]==D["pax"]+D["unserved"]==A["base_n"]
    info=dict(scene=A["scene"],rep=A["rep"],base_n=A["base_n"],fleet=A["fleet"],
              unserved=C["unserved"],full_links=A["connections"],less_links=C["connections"])
    # 前两组差为承货相对本供给纯客，后两组为同一规则下维持相对减班。
    for left,right in ("BA","DC","AC","BD","BC"):
        z,people=group[left]
        base,people0=group[right]
        tag=left+right
        if tag in ("BA","DC"):
            assert people.keys()==people0.keys()
        else:
            assert set(people0)<set(people)
        for o in people0:
            eq(people[o]["promise"],people0[o]["promise"])
        stranded=set(people)-set(people0)
        added=sum(people[o]["ok"] for o in stranded)
        gains=sum(people[o]["ok"] and not u["ok"] for o,u in people0.items())
        losses=sum(not people[o]["ok"] and u["ok"] for o,u in people0.items())
        assert z["paxok"]-base["paxok"]==added+gains-losses
        info[tag+"_new_ok"]=added
        info[tag+"_gains"]=gains
        info[tag+"_losses"]=losses
        for metric in ("paxok","accepted","cargo","both","km","duration","overtime","late_return","depart_late","pay","dual","pay10"):
            info[tag+"_"+metric]=z[metric]-base[metric]
        for money,metric,w in (("pay","cargo",0),("dual","both",0),("pay10","cargo",10)):
            eq(info[tag+"_"+money],8*info[tag+"_"+metric]-info[tag+"_km"]-13.4*info[tag+"_overtime"]-w*info[tag+"_duration"]/60)
    for money in ("pay","dual","pay10"):
        # pay 等为收入减成本，cost_* 为净支出差，符号相反。
        info["cost_one_side_"+money]=-info["BC_"+money]
        info["cost_pure_"+money]=-info["AC_"+money]
        info["cost_shared_"+money]=-info["BD_"+money]
        info["comp_"+money]=info["BA_"+money]-info["DC_"+money]
        eq(info["comp_"+money],info["cost_pure_"+money]-info["cost_shared_"+money])
        eq(info["BA_"+money],info["cost_pure_"+money]-info["cost_one_side_"+money])
    info["paxok_change"]=info["BD_paxok"]-info["AC_paxok"]
    assert info["paxok_change"]==info["BA_paxok"]-info["DC_paxok"]
    for label in LABELS:
        z,ps=group[label]
        b,qs=group["A" if label in ("A","B") else "C"]
        z["lost"]=sum(qs[o]["ok"] and not ps[o]["ok"] for o in qs)
        z["recovered"]=sum(not qs[o]["ok"] and ps[o]["ok"] for o in qs)
        for k in ("km","duration","overtime"):
            z["d"+k]=z[k]-b[k]
        z["full"]=z["pay"]-b["pay"]
        z["timely"]=z["dual"]-b["dual"]
        z["full10"]=z["pay10"]-b["pay10"]
    return info


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw",type=Path,default=RAW)
    parser.add_argument("--inputs",action="store_true")
    parser.add_argument("--partial",action="store_true")
    parser.add_argument("--csv",type=Path,help="新建逐次长表。")
    parser.add_argument("--pairs",type=Path,help="新建配对表。BA/DC 是维持与减班各自承货增量，AC/BD 是同规则下维持减去减班，comp 是 BA 减 DC。")
    parser.add_argument("--compare",type=Path,help="有 scene、rep、label 字段的逐次参考表。")
    args=parser.parse_args()
    sc=schedules()
    for full in (True,False):
        rows=[z for (i,b),z in sc.items() if b==full]
        print("维持" if full else "减班","场景/车次/客单/候选货单/可用车辆/实际配车/接续",
              len(rows),sum(len(z[3]) for z in rows),sum(len(z[6]) for z in rows),
              sum(len(z[-2])-len(z[6]) for z in rows),sum(len(set(z[9])) for z in scenarios().values()),
              sum(len(set(z[9])) for z in rows),sum(sum(p>=0 for p in z[8]) for z in rows))
    if args.inputs:
        return
    old={(int(q["scene"]),int(q["rep"]),q["arm"]):q for q in rows_csv(SUPPLY/"runs.csv.gz")
         if q["supply"]=="less" and (q["arm"],int(q["reserve"])) in (("B1",0),("B3",20))}
    assert len(old)==1920
    controls={}
    if args.compare:
        for v in rows_csv(args.compare):
            key=(int(v["scene"]),int(v["rep"]),v["label"])
            assert key not in controls
            controls[key]=v
    files=sorted(args.raw.glob("*.json.gz"))
    assert files,"没有完整配对日志"
    stats={}
    pairs=[]
    agree=identical=0
    fields="pax trip demand accepted cargo both pickup ride either own5 early paxok km duration overtime late_return moves passmoves events legs tries caps base_n unserved".split()
    for file in files:
        with gzip.open(file) as f:
            data=json.load(f)
        assert tuple(x["label"] for x in data)==LABELS
        with gzip.open(OLD/"raw"/file.name) as f:
            previous={x["arm"]:x for x in json.load(f) if (x["arm"],x["reserve"],x["guard"]) in (("B1",0,False),("B3",20,True))}
        group={}
        for x in data:
            i,j,label=x["i"],x["rep"],x["label"]
            assert file.name==f"{i:03}_{j:02}.json.gz" and (i,j,label) not in stats
            try:
                row,_,ps,trips=audit(x)
            except Exception:
                print(file,label,flush=True)
                raise
            if label in ("A","B"):
                orig=previous[x["arm"]]
                assert all(x[k]==v for k,v in orig.items())
                identical+=1
            elif not row["connections"]:
                compare(row,old[i,j,x["arm"]],fields)
                agree+=1
            group[label]=(row,ps)
            stats[i,j,label]=row
        pairs.append(contrast(group))
        if args.compare:
            for label,(row,ps) in group.items():
                compare(row,controls[i,j,label],fields+"fleet connections depart_late depart_5 depart_delay lost recovered subok dkm dduration dovertime full timely".split())
    if not args.partial:
        assert set(stats)=={(i,j,lab) for i in scenarios() for j in range(30) for lab in LABELS}
        assert len(pairs)==960 and identical==1920 and agree==1860
        if args.compare:
            assert set(controls)==set(stats)
    print("配对日志/回放/维持与原接续日志一致/减班无接续与原独立出场汇总一致",len(files),len(stats),identical,agree)
    print("组别 客单 已排达标 未排 车次 接续 晚发 超时 闭场后返场 接受 交付 双窗 同供给达标转未达标/反向 承货增量结余交付/双窗/另计时间")
    for label in LABELS:
        b=[r for k,r in stats.items() if k[2]==label]
        print(label,*(sum(v[k] for v in b) for k in "pax paxok unserved trip connections depart_late overtime late_return accepted cargo both lost recovered".split()),
              *(round(mean(v[k] for v in b),6) for k in ("full","timely","full10")))
    print("维持相对减班 达标净增/未排中达标/共同客单恢复/共同客单损失 交付计平均增支/单位增支")
    for tag in ("AC","BD","BC"):
        dk=sum(q[tag+"_paxok"] for q in pairs)
        cost=-sum(q[tag+"_pay"] for q in pairs)
        print(tag,dk,*(sum(q[tag+"_"+k] for q in pairs) for k in ("new_ok","gains","losses")),
              round(cost/len(pairs),6),round(cost/dk,6) if dk else "—")
    print("平均补偿 交付/双窗/另计10元每车小时",*(round(mean(v[k] for v in pairs),6) for k in ("comp_pay","comp_dual","comp_pay10")))
    if args.csv:
        write_csv(args.csv,list(stats.values()))
    if args.pairs:
        write_csv(args.pairs,pairs)


if __name__=="__main__":
    main()
