"""分解维持班次与减班两组的交付货单，项目根目录运行，仅需 Python 标准库。

python3 -B experiments/fleet_supply_20261219/flows.py [--csv 新建的逐货单文件.csv]
每笔按场景、交通复制、货单号配对。先将局部车次映射回原重编车次号，
再判断是否为减班时停开的一趟。同行要求客货在同一趟的同一正里程路段在车。
统计单位为货单回放观测，非不重复的原始货单。只核算货量，不将净收支分摊到订单。
"""
import argparse
from collections import defaultdict
from pathlib import Path
import csv,gzip,json

EXP=Path("experiments")
SU=EXP/"fleet_supply_20261219"
TOL=.006
if not __debug__:
    raise RuntimeError("复核须启用 assert")


def inputs():
    out={}
    with (EXP/"sz_replan_20261212"/"input.txt").open() as f:
        for header in f:
            i,n=map(int,header.split())
            for _ in range(n):
                next(f)
            km=[list(map(float,next(f).split())) for _ in range(101)]
            for _ in range(202):
                next(f)
            w=[list(map(float,next(f).split())) for _ in range(101)]
            assert len(km)==len(w)==101 and all(len(row)==101 for row in km)
            out[i]=km,w,n
    return out


def orders(x,km,w):
    # 乘客/货物在取点服务完成后上车、在送点下车。途经零长度段不构成同行。
    ids=x["ids"]
    at=defaultdict(set)
    by_order={}
    along=defaultdict(float)
    service={}
    released=set()
    for e in x["log"]:
        ev=e["event"]
        if ev=="release":
            released.add(e["order"])
        if ev=="accept":
            v=e["order"]
            assert v in released and v not in by_order
            by_order[v]=ids[e["trip"]]
            assert bool(e["initial"])==bool(w[v][2])
        if ev not in ("service","return","leg_start","return_leg_start"):
            continue
        k=ids[e["trip"]]
        live=at[k]
        if ev=="service":
            v=e["node"]
            o=(v-1)%50+1
            assert v not in service and by_order[o]==k
            service[v]=e
            if v<=50:
                assert o not in live
                live.add(o)
            else:
                live.remove(o)
        elif ev=="leg_start":
            length=km[e["source"]][e["target"]]
            assert length>=0
            if length>0 and any(w[o][2]>0 for o in live):
                for o in live:
                    if w[o][3]>0:
                        along[o]+=length
        else:
            assert not live
    assert all(not a for a in at.values()) and len(service)==2*len(by_order)
    freight={}
    for o,k in by_order.items():
        if w[o][3]<=0:
            continue
        up,down=service[o],service[o+50]
        completed=down["finish"]<=360+TOL
        both=completed and up["start"]<=w[o][1]+TOL and down["arrival"]<=w[o+50][1]+TOL
        freight[o]=dict(trip=k,done=int(completed),both=int(both),shared=int(along[o]>0),
                        mixed_km=along[o])
    return freight


def summarize(rows,variant,name):
    f=[u for u in rows if u["variant"]==variant and (name=="all" or u["group"]==name)]
    done=[r for r in f if r["done"]]
    print(variant,name,len(f),len(done),sum(r["both"] for r in done),sum(r["shared"] for r in done),
          sum(r["both"] and r["shared"] for r in done),len({(r["scene"],r["order"]) for r in done}))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv",type=Path,help="可选输出 B/D 各自逐笔接受日志，不覆盖原文件。")
    opt=parser.parse_args()
    sc=inputs()
    removed={q["scene"]:q["remove"] for q in json.loads((EXP/"trip_supply_20261213"/"alternatives.json").read_text())
             if q["delta"]==5 and q["main"]}
    assert len(sc)==len(removed)==32 and set(sc)==set(removed)
    rows=[]
    for i,(km,w,n) in sorted(sc.items()):
        for j in range(30):
            with gzip.open(SU/"raw"/f"{i:03}_{j:02}.json.gz") as f:
                a,b,c,d=json.load(f)
            assert [x["label"] for x in (a,b,c,d)]==list("ABCD")
            assert all((x["i"],x["rep"])==(i,j) for x in (a,b,c,d))
            assert a["ids"]==b["ids"]==list(range(n))
            assert c["ids"]==d["ids"]==[k for k in range(n) if k!=removed[i]]
            B=orders(b,km,w)
            D=orders(d,km,w)
            for o in sorted(B.keys()|D.keys()):
                if o in B and o in D:
                    tag="common_same" if B[o]["trip"]==D[o]["trip"] else "common_other"
                elif o in B:
                    tag="full_removed" if B[o]["trip"]==removed[i] else "full_retained"
                else:
                    tag="less_only"
                for variant,x in (("B",B),("D",D)):
                    if o in x:
                        rows.append(dict(scene=i,rep=j,order=o,removed=removed[i],variant=variant,group=tag,**x[o]))
    assert len(rows)==len({(r["scene"],r["rep"],r["order"],r["variant"]) for r in rows})
    assert all(r["done"] for r in rows),"存在未交付的已接货单，应单独核算，不直接以接受集合替代交付集合。"
    print("B 维持承货，D 减班承货。common_same 共同且原车次相同，common_other 共同但原车次不同。")
    print("full_removed 仅维持时交付且乘减班停开车次，full_retained 仅维持时交付且乘保留车次，less_only 仅减班时交付。")
    print("方案 分组 接受 交付 双窗达标 与乘客同行 同行且双窗达标 去重订单数")
    for v in ("B","D"):
        for tag in ("all","common_same","common_other","full_removed","full_retained","less_only"):
            summarize(rows,v,tag)
    print("按场景列交付、双窗、同行、同行且双窗达标")
    for i in sorted({r["scene"] for r in rows}):
        for v in ("B","D"):
            g=[r for r in rows if r["scene"]==i and r["variant"]==v]
            if g:
                print(i,v,sorted(set(r["group"] for r in g)),len(g),sum(r['both'] for r in g),
                      sum(r['shared'] for r in g),sum(r['shared']*r['both'] for r in g))
    if opt.csv:
        with opt.csv.open("x",encoding="utf-8-sig",newline="") as f:
            w=csv.DictWriter(f,fieldnames=rows[0].keys())
            w.writeheader()
            w.writerows(rows)


if __name__=="__main__":
    main()
