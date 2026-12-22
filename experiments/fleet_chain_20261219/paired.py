"""双样本两层配对复算，依赖 NumPy。可从任意目录运行。

python3 -B paired.py [--source 实验目录] [--out 输出目录]
默认从脚本目录或当前工作目录下 experiments/fleet_chain_20261219 读取，
输出到脚本目录。两批分别重置种子 261212。金额单位元，时间单位分钟，
比率差单位百分点。保本价格用总增量成本除以相应可结算货量总数。
"""
from pathlib import Path
import argparse, csv, gzip
import numpy as np

HERE = Path(__file__).resolve().parent
SEED, DRAWS, BATCH = 261212, 10000, 100
RATE = 1.001872
ARMS = ("B1","B2","B3","B2G","B3G")
PAIRS = (("B2","B1"),("B3","B1"),("B2G","B1"),("B3G","B1"),("B2G","B2"),("B3G","B3"))
METRICS = ("paxok_rate","both","pay","dual","pay10","depart_late_rate")
FIELDS = ("pax","paxok","trip","fleet","connections","depart_late","depart_5",
          "cargo","both","km","duration","overtime","late_return","demand","lost","recovered")
if not __debug__:
    raise RuntimeError("复核须启用 assert")


def csvout(path,rows):
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def load(path,n):
    groups={a:{} for a in ARMS}
    with gzip.open(path,"rt",encoding="utf-8-sig") as f:
        for v in csv.DictReader(f):
            assert v["guard"] in ("True","False") and float(v["cv"])==.2 and int(v["lead"])==0
            name=v["arm"]+("G" if v["guard"]=="True" else "")
            assert int(v["reserve"])=={"B1":0,"B2":10,"B3":20}[v["arm"]]
            key=(int(v["scene"]),int(v["rep"]))
            assert key not in groups[name]
            groups[name][key]=[float(v[k]) for k in FIELDS]
    scenes=sorted({i for i,j in groups["B1"]})
    order=[(i,j) for i in scenes for j in range(30)]
    assert len(scenes)==n and all(sorted(g)==order for g in groups.values())
    arrays={}
    for name,g in groups.items():
        m=np.asarray([g[k] for k in order],dtype=float)
        assert np.isfinite(m).all()
        d=dict(zip(FIELDS,m.T))
        assert np.all(d["both"]<=d["cargo"]) and np.all(d["cargo"]<=d["demand"])
        assert np.all(d["paxok"]<=d["pax"]) and np.all(d["depart_late"]<=d["connections"])
        assert np.all(d["trip"]-d["connections"]==d["fleet"])
        for st in ("pax","trip","demand","fleet","connections"):
            assert np.all(np.ptp(d[st].reshape(n,30),axis=1)==0)
            if name!="B1":
                assert np.array_equal(d[st],arrays["B1"][st])
        d["pay"]=8*d["cargo"]-d["km"]-13.4*d["overtime"]
        d["dual"]=8*d["both"]-d["km"]-13.4*d["overtime"]
        d["pay10"]=d["pay"]-d["duration"]/6
        arrays[name]=d
        assert np.array_equal(d["paxok"]-arrays["B1"]["paxok"],d["recovered"]-d["lost"])
    base=arrays["B1"]
    assert tuple(base[k].sum()/30 for k in ("pax","trip","demand","fleet","connections"))=={
        32:(958,171,629,161,10),94:(2799,506,1881,463,43)}[n]
    return set(scenes),arrays


def levels(n,d):
    base=d["B1"]
    for a,r in d.items():
        def delta(k):return (r[k]-base[k]).sum()
        def ratio(k):return 100*r[k].sum()/r[{"paxok":"pax","overtime":"trip","depart_late":"connections"}[k]].sum()
        count=n*30
        cost=RATE*delta("km")+13.4*delta("overtime")
        h=delta("duration")/60
        row=dict(scenes=n,rule=a,runs=count,**{k:int(r[k].sum()) for k in FIELDS if k not in ("km","duration")},
                 paxok_pct=ratio("paxok"),overtime_pct=ratio("overtime"),late_pct=ratio("depart_late"),
                 dkm=delta("km")/count,dminutes=delta("duration")/count,dovertime=delta("overtime")/count,
                 pay=delta("pay")/count,dual=delta("dual")/count,pay10=delta("pay10")/count,
                 dual10=(delta("dual")-10*h)/count,unit_km=RATE)
        for w in (0,10):
            for k in ("cargo","both"):
                row[f"break_even_{k}_{w}"]=(cost+w*h)/r[k].sum() if r[k].sum() else ""
        yield row


def intervals(n,d):
    # 先一次生成全部场景抽样，再按批次生成场景内复制，与 stats.py 的随机数顺序一致。
    # 重抽在全部组间同步。各率以重抽后合计量求商。没有接续的重抽仅剔除晚发率。
    rng=np.random.default_rng(SEED)
    ids=rng.integers(n,size=(DRAWS,n,1))
    cols=[]
    for a,b in PAIRS:
        for k in ("paxok","both","pay","dual","pay10","depart_late"):
            cols.append(d[a][k]-d[b][k])
    mat=np.column_stack(cols+[d["B1"]["pax"],d["B1"]["connections"]])
    cnt=n*30
    rows=np.empty((DRAWS+1,mat.shape[1]))
    rows[0]=mat.sum(0)
    for start in range(0,DRAWS,BATCH):
        count=min(BATCH,DRAWS-start)
        index=ids[start:start+count]*30+rng.integers(30,size=(count,n,30))
        weights=np.empty((count,cnt))
        for t,ix in enumerate(index.reshape(count,cnt)):
            weights[t]=np.bincount(ix,minlength=cnt)
        rows[start+1:start+1+count]=weights@mat
    for p,(a,b) in enumerate(PAIRS):
        for j,k in enumerate(METRICS):
            v=rows[:,p*len(METRICS)+j]
            if j in (0,5):
                den=rows[:,-2 if j==0 else -1]
                v=np.divide(100*v,den,where=den>0,out=np.full_like(v,np.nan))
            else:
                v=v/cnt
            q=v[1:][np.isfinite(v[1:])]
            low,high=np.percentile(q,[2.5,97.5])
            yield dict(scenes=n,pair=a+"-"+b,metric=k,mean=v[0],lo=low,hi=high,
                       valid_draws=len(q),draws=DRAWS,seed=SEED)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path)
    parser.add_argument("--out",type=Path,default=HERE)
    opt=parser.parse_args()
    src=opt.source or (HERE if (HERE/"audit.csv.gz").exists() else Path("experiments/fleet_chain_20261219"))
    dest=opt.out
    dest.mkdir(parents=True,exist_ok=True)
    stats,ci,log,seen=[],[],[],set()
    log.append("主账 1元/km、8元/笔、13.4元/超时趟。保本价按1.001872元/km，工时仅含各趟出场至返场。")
    log.append("区间双层配对重抽10000次，种子261212，各批独立重置。各项为未校正多重比较的百分位区间。")
    for n,fname in [(32,"audit.csv.gz"),(94,"audit94.csv.gz")]:
        scenes,data=load(src/fname,n)
        assert not scenes&seen
        seen.update(scenes)
        summary=list(levels(n,data))
        result=list(intervals(n,data))
        stats.extend(summary)
        ci.extend(result)
        log.append(f"{n}场景 × 30复制 × 5方案，最低有效重抽数 {min(q['valid_draws'] for q in result)}")
        log.append("方案  Δ公里/次  Δ车分/次  保本价（交付0 双窗0 交付10 双窗10）")
        for r in summary:
            prices=" ".join(f"{r[k]:.4f}" if r[k]!="" else "—" for k in r if k.startswith("break_even"))
            log.append(f"{r['rule']} {r['dkm']:.5f} {r['dminutes']:.5f} {prices}")
        log.append("组差：客单达标率百分点、双窗量/次、交付增量、双窗增量、另计10元/车小时交付增量、晚发率百分点")
        for a,b in PAIRS:
            name=a+"-"+b
            v=[q for q in result if q["pair"]==name]
            log.append(name+" "+" ".join(f"{q['mean']:.4f}[{q['lo']:.4f},{q['hi']:.4f}]" for q in v))
    if (src/"intervals.csv").exists():
        with (src/"intervals.csv").open(encoding="utf-8-sig") as f:
            archived={(v["pair"],v["metric"]):v for v in csv.DictReader(f)}
        for v in ci:
            if v["scenes"]!=32:continue
            u=archived[v["pair"],v["metric"]]
            assert max(abs(v[t]-float(u[t])) for t in ("mean","lo","hi"))<1e-8,(v,u)
        log.append("主组 36 项点估计与区间同原 intervals.csv 核对通过，允许差1e−8。")
    assert len(stats)==10 and len(ci)==72
    csvout(dest/"paired_levels.csv",stats)
    csvout(dest/"paired_intervals.csv",ci)
    message="\n".join(log)+"\n"
    (dest/"paired.log").write_text(message,encoding="utf-8")
    print(message,end="")


if __name__=="__main__":
    main()
