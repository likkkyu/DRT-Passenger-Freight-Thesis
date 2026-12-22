"""独立核验同源扩展样本，项目根目录运行 python3 -B experiments/fleet_chain_20261219/check94.py。
依赖 numpy、torch 和同目录 check.py。只读取原始正式场景、重编站序、标定参数和日志。
--compare 可选，对照逐次结果。--partial 允许只检查一部分完整文件。"""
import argparse,csv,gzip,heapq,json,random
from functools import lru_cache
from statistics import mean
from pathlib import Path
import numpy as np
import torch
import check as core

EXP = Path("experiments")
N = EXP/"wtc_guard_20261214"
ROOT = EXP/"fleet_chain_20261219"
ROAD = EXP/"shenzhen_real_road_20261112"/"road_native_formal_test_v1_seed2026111401_n128.pt"

@lru_cache(maxsize=1)
def scenarios94():
    raw = torch.load(ROAD,map_location="cpu",weights_only=True)["data"]
    coeff = json.loads((EXP/"sz_time_20261212"/"affine.json").read_text())
    c,s = coeff["full"]
    fixed = json.loads((N/"fixed.json").read_text())
    assert len(raw)==len(fixed)==128 and {x["scene"] for x in fixed}==set(range(128))
    assert {q["scene"] for q in fixed if q["group"]=="dev"}==set(core.scenarios())
    assert {q["scene"] for q in fixed if q["bad"]}=={44,119}
    data = {}
    for q in fixed:
        if q["group"]!="check" or q["bad"]:
            continue
        i = q["scene"]
        a = raw[i]
        dist = a["road_distance_matrix_km"].numpy().astype(float)
        direct = a["road_travel_time_matrix_hours"].numpy().astype(float)*60.
        np.testing.assert_allclose(direct,dist*2.4,rtol=1.e-6,atol=1.e-6)
        clock = dist*(s+c/np.clip(dist,*coeff["coverage"]))
        w = np.zeros((101,5))
        w[1:,:2] = (a["time_windows"].numpy().astype(float)-10.)*60.
        w[1:,2] = np.rint(a["demand_passenger"].numpy().astype(float)*15)
        w[1:,3] = np.rint(a["demand_cargo"].numpy().astype(float)*20)
        w[1:51,4] = np.minimum(70.,np.diag(direct[1:51,51:])+30.)
        assert np.all(w[1:51,2:4]==-w[51:,2:4]) and np.all((w[1:51,2]>0)!=(w[1:51,3]>0))
        assert np.array_equal(a["node_type"].numpy()==1,w[1:,2]!=0)
        assert sorted(q["cargo"])==[j for j in range(1,51) if w[j,3]]
        w = w.tolist()
        routes = q["buffer"]
        n = len(routes)
        assert n==len(q["ref"]) and sorted(sum(routes,[]))==sorted(sum(q["ref"],[]))
        assert len(set(sum(routes,[])))==len(sum(routes,[]))
        dep,ret,first,owner = [],[],{},{}
        for k,r in enumerate(routes):
            assert len(r)>=8 and len(r)%2==0
            t = max(0.,w[r[0]][0]-float(clock[0,r[0]]))
            dep.append(t)
            live = {}
            u = 0
            for v in r:
                arrival = t+float(clock[u,v])
                t = max(arrival,w[v][0])
                if v<=50:
                    assert v not in first and t<=w[v][1]+core.TOL+core.EPS and w[v][2]
                    first[v],owner[v],live[v] = [t,None],k,t+3.
                else:
                    assert t-live.pop(v-50)<=w[v-50][4]+core.TOL+core.EPS
                    first[v-50][1] = arrival
                core.capacity(live,w)
                u,t = v,t+3.
            ret.append(t+float(clock[u,0]))
            assert not live and ret[k]<=min(360.,dep[k]+180.)+core.TOL+core.EPS
        prev,unit,succ = [-1]*n,[-1]*n,[-1]*n
        heap = []
        for k in sorted(range(n),key=lambda j:(dep[j],j)):
            if heap and heap[0][0]<=dep[k]:
                _,car,p = heapq.heappop(heap)
                prev[k],succ[p] = p,k
            else:
                car = len(heap)
            unit[k] = car
            heapq.heappush(heap,(ret[k]+5.,car,k))
        assert len(heap)==core.peak(dep,ret)
        rng = random.Random(26128931+i)
        for col in (2,3):
            rng.shuffle([j for j in range(1,51) if w[j][col]>0])
        release = {j:0. for j in first}
        for j in range(1,51):
            z = rng.random()
            if w[j][3]>0:
                hi = min(150.,w[j][1]-.001)
                lo = min(60.,hi)
                release[j] = max(.001,w[j][1]-(lo+(hi-lo)*z))
        data[i] = (dist,clock,w,routes,dep,ret,first,owner,prev,unit,succ,release)
    assert len(data)==94 and sum(len(q[3]) for q in data.values())==506
    assert sum(len(q[6]) for q in data.values())==2799
    assert sum(len(q[-1])-len(q[6]) for q in data.values())==1881
    return data


# 仅将独立核验函数的场景读取器替换成原始路网张量版本，不重写或更改主组模块。
from types import FunctionType
audit = FunctionType(core.audit.__code__,dict(vars(core),scenarios=scenarios94))
def verify(x):
    row,ride,_,_ = audit(x)
    return row,ride


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--partial",action="store_true")
    parser.add_argument("--raw",type=Path,default=ROOT/"raw94")
    parser.add_argument("--compare",type=Path)
    parser.add_argument("--csv",type=Path)
    parser.add_argument("--inputs",action="store_true",help="只核对原输入和名义接续。")
    opt = parser.parse_args()
    sc = scenarios94()
    print("样本",len(sc),"合计最低配车",sum(len(set(z[9])) for z in sc.values()),
          "含接续场景",sum(max(z[8])>=0 for z in sc.values()),
          "接续",sum(sum(p>=0 for p in z[8]) for z in sc.values()),flush=True)
    if opt.inputs:
        return
    old = {(int(d["scene"]),int(d["rep"]),d["arm"]):d for d in core.read_csv(N/"runs.csv.gz")
           if d["mode"]=="check" and d["policy"] in ("P","T20")}
    assert len(old)==94*30*2
    controls = {}
    if opt.compare:
        for v in core.read_csv(opt.compare):
            assert core.key(v) not in controls
            controls[core.key(v)] = v
    fields = "pax trip demand accepted cargo both pickup ride either own5 early paxok km duration overtime late_return moves passmoves events legs tries caps".split()
    more = "fleet connections depart_late depart_delay depart_5 lost recovered subok dkm dduration dovertime full timely".split()
    pairs = sorted(opt.raw.glob("*.json.gz"))
    assert pairs,"没有完整日志。"
    output = {}
    matched = 0
    for path in pairs:
        with gzip.open(path) as f:
            logs = json.load(f)
        assert len(logs)==5 and {(x["arm"],x["reserve"],x["guard"]) for x in logs}==set(core.ARMS)
        paired = {}
        for x in logs:
            i,j = x["i"],x["rep"]
            assert path.name==f"{i:03}_{j:02}.json.gz" and i in sc
            try:
                row,_,ps,trips = audit(x)
            except Exception:
                print("异常日志",path,x["arm"],x["reserve"],x["guard"],flush=True)
                raise
            z = core.key(row)[2:]
            assert core.key(row) not in output
            paired[z] = (row,ps,trips)
            output[core.key(row)] = row
            if not row["guard"] and row["arm"] in ("B1","B3") and max(v["delay"] for v in trips)<core.EPS:
                core.compare(row,old[i,j,row["arm"]],fields)
                matched += 1
        b,p0,_ = paired[core.ARMS[0]]
        for z,(r,p,t) in paired.items():
            assert p.keys()==p0.keys()
            if z[2] and not r["connections"]:
                core.compare(r,paired[z[:2]+(False,)][0],fields)
            for o,v in p.items():
                assert v["trip"]==p0[o]["trip"]
                core.eq(v["promise"],p0[o]["promise"])
            linked = [o for o in p if t[p[o]["trip"]]["prev"]>=0]
            r["subpax"] = len(linked)
            r["subok"] = sum(p[o]["ok"] for o in linked)
            r["lost"] = sum(p0[o]["ok"] and not v["ok"] for o,v in p.items())
            r["recovered"] = sum(not p0[o]["ok"] and v["ok"] for o,v in p.items())
            assert r["recovered"]-r["lost"]==r["paxok"]-b["paxok"]
            alt = paired[z[:2]+(False,)][1] if z[2] else p0
            r["paired_lost"] = sum(alt[o]["ok"] and not p[o]["ok"] for o in p)
            r["paired_recovered"] = sum(not alt[o]["ok"] and p[o]["ok"] for o in p)
            r["max_delay"] = max(v["delay"] for v in t)
            for name in ("km","duration","overtime"):
                r["d"+name] = r[name]-b[name]
            cost = r["dkm"]+r["dovertime"]*13.4
            r["full"] = r["cargo"]*8-cost
            r["timely"] = r["both"]*8-cost
            if opt.compare:
                core.compare(r,controls[core.key(r)],fields+more)
    if not opt.partial:
        assert set(output)=={(i,j,*z) for i in sc for j in range(30) for z in core.ARMS}
        if opt.compare:
            assert set(output)==set(controls)
    print("日志",len(pairs),"回放",len(output),"B1及B3无门槛且无晚发，与旧档逐次吻合",matched)
    print("策略 接续 晚发 超5分 晚发总分 超时 客单 达标 后趟客单 后趟达标 相对B1转失约/恢复 相对同策略无保护转失约/恢复 交付 双窗 平均交付与双窗增量 另计10元工时两增量")
    for z in core.ARMS:
        b = [v for k,v in output.items() if k[2:]==z]
        print(z,*(round(sum(v[k] for v in b),4) for k in ("connections","depart_late","depart_5",
              "depart_delay","overtime","pax","paxok","subpax","subok","lost","recovered")),
              *([sum(v[k] for v in b) for k in ("paired_lost","paired_recovered")] if z[2] else ["—","—"]),
              sum(v["cargo"] for v in b),sum(v["both"] for v in b),
              *(round(mean(v[k]-w*v["dduration"]/60 for v in b),6) for w in (0,10) for k in ("full","timely")))
    if opt.csv:
        with (gzip.open(opt.csv,"xt") if str(opt.csv).endswith(".gz") else opt.csv.open("x")) as f:
            writer = csv.DictWriter(f,fieldnames=list(next(iter(output.values()))))
            writer.writeheader()
            writer.writerows(output.values())


if __name__=="__main__":
    main()
