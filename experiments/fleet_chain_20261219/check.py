"""固定实体车接续的独立事件复核。仅用标准库，从项目根目录运行。

python3 -B experiments/fleet_chain_20261219/check.py
可选 --raw DIR, --csv FILE, --compare FILE, --partial。
不导入调度器或原有审计器。读取重编输入、B1 站序及标定系数，按日志逐事件
重建行车、服务、首诺、接货可行性、接续与结果。只复核被接受的候选及日志
所报预算范围，不声称穷举了所有被拒候选或证明策略最优。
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
RAW = EXP / "fleet_chain_20261219" / "raw"
ARMS = (("B1",0,False), ("B2",10,False), ("B3",20,False),
        ("B2",10,True), ("B3",20,True))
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


def audit(x):
    i,j,a,r,g = (x[key] for key in ("i","rep","arm","reserve","guard"))
    assert (a,r,g) in ARMS and isinstance(g,bool) and 0<=j<30
    assert x["lead"]==0 and x["limit"]==1500 and x["cv"]==.2
    counts = x["counts"]
    assert counts and all(isinstance(z,int) and 0<=z<=1500 for z in counts)
    dist,m,w,ref,dep,ret,first,owner,prev,unit,succ,release = scenarios()[i]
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
            mult = multiplier(i,j,t,u,v,k,z["step"])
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
    row = dict(scene=i,rep=j,cv=.2,arm=a,reserve=r,guard=g,lead=0,pax=len(first),
               trip=n,demand=len(release)-len(first),accepted=len(choices),cargo=cargo,both=both,
               pickup=pickup,ride=excess,either=either,own5=own5,early=0,paxok=paxok,
               km=distance,duration=sum(intervals),overtime=sum(y>180+TOL for y in intervals),
               late_return=sum(y>360+TOL for y in returned),moves=moves,passmoves=moved,
               events=len(x["log"]),legs=legs,tries=sum(counts),caps=counts.count(1500),
               fleet=len(set(unit)),connections=sum(p>=0 for p in prev),
               depart_late=sum(y>TOL for y in delays),depart_delay=sum(delays),
               depart_5=sum(y>5+TOL for y in delays))
    return row,ride,details,trips


def verify(x):
    row,ride,_,_ = audit(x)
    return row,ride


def key(row):
    return int(row["scene"]),int(row["rep"]),row["arm"],int(row["reserve"]),str(row["guard"]).lower() in ("true","1","1.0")


def read_csv(path):
    with (gzip.open(path,"rt") if str(path).endswith(".gz") else open(path)) as f:
        yield from csv.DictReader(f)


def compare(row,other,metrics):
    for k in metrics:
        if k not in other:
            continue
        try:
            eq(float(row[k]),float(other[k]))
        except (ValueError,AssertionError) as ex:
            raise AssertionError((key(row),k,row[k],other[k])) from ex


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw",type=Path,default=RAW)
    parser.add_argument("--csv",type=Path,help="可选输出逐次独立统计，路径不得已存在。")
    parser.add_argument("--compare",type=Path,help="核对独立统计与另一份逐次结果。")
    parser.add_argument("--partial",action="store_true",help="仅检查已归档的完整配对文件。")
    args = parser.parse_args()
    base = {}
    for d in read_csv(EXP/"promise_floor_20261213"/"runs.csv.gz"):
        if int(d["lead"])==0 and (d["arm"],int(d["reserve"]),False) in ARMS:
            base[int(d["scene"]),int(d["rep"]),d["arm"]] = d
    assert len(base)==2880
    metrics = "pax trip demand accepted cargo both pickup ride either own5 early paxok km duration overtime late_return moves passmoves events legs tries caps".split()
    controls = {}
    if args.compare:
        for q in read_csv(args.compare):
            assert key(q) not in controls
            controls[key(q)] = q
    pairs = sorted(args.raw.glob("*.json.gz"))
    assert pairs, "没有可复核的日志。"
    all_rows = {}
    affected = defaultdict(set)
    unchanged = 0
    for path in pairs:
        with gzip.open(path) as fp:
            rows = json.load(fp)
        assert len(rows)==len(ARMS)
        assert set((x["arm"],x["reserve"],x["guard"]) for x in rows)==set(ARMS)
        checked = {}
        for x in rows:
            i,j = x["i"],x["rep"]
            assert path.name==f"{i:03}_{j:02}.json.gz"
            try:
                row,_,people,trips = audit(x)
            except Exception:
                print("异常日志",path,x["arm"],x["reserve"],x["guard"],flush=True)
                raise
            assert key(row) not in all_rows
            z = key(row)[2:]
            checked[z] = (row,people,trips)
            all_rows[key(row)] = row
            if args.compare:
                other = controls[key(row)]
                compare(row,other,metrics+["fleet","connections","depart_late","depart_delay","depart_5"])
            if not row["guard"] and max(v["delay"] for v in trips)<EPS:
                # 接续未引起延后且未设置接单门槛，须逐项复现平行发车。
                compare(row,base[i,j,row["arm"]],metrics)
                unchanged += 1
            if row["depart_late"]:
                affected[z].add(i)
        d0,p0,_ = checked[ARMS[0]]
        for z,(row,ps,trips) in checked.items():
            assert ps.keys()==p0.keys()
            if z[2] and not row["connections"]:
                compare(row,checked[z[:2]+(False,)][0],metrics)
            for o,v in ps.items():
                assert v["trip"]==p0[o]["trip"]
                eq(v["promise"],p0[o]["promise"])
            row["lost"] = sum(p0[o]["ok"] and not v["ok"] for o,v in ps.items())
            row["recovered"] = sum(not p0[o]["ok"] and v["ok"] for o,v in ps.items())
            assert row["paxok"]-d0["paxok"]==row["recovered"]-row["lost"]
            linked = [o for o in ps if trips[ps[o]["trip"]]["prev"]>=0]
            row["follow_pax"] = len(linked)
            row["follow_ok"] = sum(ps[o]["ok"] for o in linked)
            row["follow_lost"] = sum(p0[o]["ok"] and not ps[o]["ok"] for o in linked)
            row["follow_recovered"] = sum(not p0[o]["ok"] and ps[o]["ok"] for o in linked)
            row["max_delay"] = max(t["delay"] for t in trips)
            row["new_late"] = sum(v["late"] and not p0[o]["late"] for o,v in ps.items())
            row["rescued_late"] = sum(not v["late"] and p0[o]["late"] for o,v in ps.items())
            if z[2]:
                dprev,pprev,tprev = checked[z[:2]+(False,)]
            else:
                dprev,pprev,tprev = checked[ARMS[0]]
            row["vs_unguarded_lost"] = sum(pprev[o]["ok"] and not v["ok"] for o,v in ps.items())
            row["vs_unguarded_recovered"] = sum(not pprev[o]["ok"] and v["ok"] for o,v in ps.items())
            row["vs_unguarded_link_lost"] = sum(pprev[o]["ok"] and not ps[o]["ok"] for o in linked)
            row["vs_unguarded_link_recovered"] = sum(not pprev[o]["ok"] and ps[o]["ok"] for o in linked)
            assert row["vs_unguarded_recovered"]-row["vs_unguarded_lost"]==row["paxok"]-dprev["paxok"]
            row["dkm"] = row["km"]-d0["km"]
            row["dovertime"] = row["overtime"]-d0["overtime"]
            row["dduration"] = row["duration"]-d0["duration"]
            cost = row["dkm"]+13.4*row["dovertime"]
            row["full"] = 8*row["cargo"]-cost
            row["timely"] = 8*row["both"]-cost
            if args.compare:
                compare(row,controls[key(row)],["dkm","dovertime","dduration","full","timely"])
    if not args.partial:
        assert set(all_rows)=={(i,j,*z) for i in scenarios() for j in range(30) for z in ARMS}
        if args.compare:
            assert set(all_rows)==set(controls)
    print("配对日志文件",len(pairs),"回放",len(all_rows),"与未加接续约束旧档逐项吻合的无门槛且无延后回放",unchanged)
    print("方案  接续数 晚发 晚发超5分 延后分钟总量 受影响场景 超时 达标客单 交付 双窗 平均交付增量 平均双窗增量")
    for z in ARMS:
        b = [v for k,v in all_rows.items() if k[2:]==z]
        print(z,*(round(sum(v[k] for v in b),4) for k in ("connections","depart_late","depart_5","depart_delay")),
              len(affected[z]),*(sum(v[k] for v in b) for k in ("overtime","paxok","cargo","both")),
              *(round(mean(v[k] for v in b),6) for k in ("full","timely")))
    print("方案  相对B1达标转失约/恢复  后趟客单/达标/转失约/恢复  保护组相对同策略无保护转失约/恢复/其中后趟转失约/恢复  最长晚发")
    for z in ARMS:
        b = [v for k,v in all_rows.items() if k[2:]==z]
        print(z,*(sum(v[k] for v in b) for k in ("lost","recovered","follow_pax","follow_ok","follow_lost","follow_recovered")),
              *([sum(v[k] for v in b) for k in ("vs_unguarded_lost","vs_unguarded_recovered","vs_unguarded_link_lost","vs_unguarded_link_recovered")] if z[2] else ["—"]*4),
              round(max(v["max_delay"] for v in b),4))
        print("  每次较B1增程/车分钟/另计工时后按交付及双窗结算增量",
              round(mean(v["dkm"] for v in b),5),round(mean(v["dduration"] for v in b),5),
              *(round(mean(v[k]-v["dduration"]/6 for v in b),6) for k in ("full","timely")))
    if args.csv:
        with (gzip.open(args.csv,"xt") if str(args.csv).endswith(".gz") else args.csv.open("x")) as f:
            writer = csv.DictWriter(f,fieldnames=list(next(iter(all_rows.values()))))
            writer.writeheader()
            writer.writerows(all_rows.values())


if __name__=="__main__":
    main()
