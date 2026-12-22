"""Write results after replay and compare service under a common end-to-end budget."""
import json
from pathlib import Path
import numpy as np
from run import (HERE,read,DEFAULT_POOL,torch,audit_routes,RoadRouteEngine)

p=read(HERE/"formal/protocol.json")
a=read(HERE/"formal/analysis.json")
def mean(key):
    return a[key][0]
def interval(key):
    x,l,u=a[key]
    return f"{x:+.3f} [{l:.3f}, {u:.3f}]"
sample=torch.load(DEFAULT_POOL,weights_only=True)["data"]
b=read(HERE/"equal_time/protocol.json")
assert b["indices"]==p["indices"]
scores={k:[] for k in ("neural","insertion")}
for i in p["indices"]:
    for k,r in read(HERE/f"equal_time/scene_{i:03}.json").items():
        chk=audit_routes(sample[i],r["routes"],p["config"],vehicles=9)
        cost=RoadRouteEngine(sample[i],p["config"],p["profile"],vehicles=9).cost(r["routes"])
        assert chk["valid"] and abs(cost["objective"]-r["cost"]["objective"])<1e-7
        scores[k].append([2*cost["completed"],cost["energy"],int(r["timely"])])
n,t=(np.mean(scores[k],axis=0) for k in ("neural","insertion"))
s="""### 5.9.12 区域预约公交的能耗偏好与客运服务

从既有128个深圳路网N50场景中按固定种子无放回抽取32例。采用道路模型冻结检查点（种子1234）的初解和严格插入初解，各自固定已接订单编号、路线起点与最多9趟的派遣上限。分别将归一化用电费用的系数设为0、1和2，在同一路网重新执行0.5秒邻域搜索。0用于移除能耗偏好，1沿用训练配置，2用于检验加倍偏好，三个值均为算法情景参数。各构造器的三个权重服务完全相同的一组订单，构造器之间允许初始接受集合不同。点估计按场景等权，区间按共同场景配对重采样20,000次。首要比较为神经初解下权重2减0的牵引用电差。

| 构造器 | 能耗权重 | 估算用电（kWh） | 总里程（km） | 派遣（趟） | 乘客上车延后（min） | 乘客在途（min） |
|---|---:|---:|---:|---:|---:|---:|
"""
for k,label in (("neural","神经构造"),("insertion","严格插入")):
    for w in (0,1,2):
        s+="| "+label+" | "+str(w)+" | "+" | ".join(f"{mean(f'{k}_{w}_{m}'):.2f}" for m in ("energy","distance","vehicles","pickup","ride"))+" |\n"
s+=f"""
固定神经初解及其已接订单集合时，权重2相对0的平均牵引用电差为{interval('neural_energy_2minus0')} kWh。基准权重1的平均用电已经接近权重2；上述区间比较的是2与0。严格插入初解内对应差为{interval('insertion_energy_2minus0')} kWh。冻结网络在三档中均未重训，差异衡量后续路线搜索响应能耗偏好的程度。各构造器使用各自服务集合，表中跨构造器的绝对用电差不能识别同订单节能优势。

另在同32例、相同原始50单上，以3秒总预算重新执行完整构造与搜索。两组采用基准能耗权重，计时包括路线引擎初始化、构造及搜索；超过截止的搜索结果回退到及时初解。神经与严格插入组合分别服务{n[0]:.2f}%和{t[0]:.2f}%的订单。该对照允许各方法自行选择订单，评价限时部署的服务能力。

仅载客参照保留各场景全部乘客请求；共享组额外开放原场景货运请求。两组均使用严格插入、相同车型、相同9趟上限和0.5秒附加搜索。场景平均乘客服务率分别为{mean('pax_rate'):.2f}%和{mean('shared_rate'):.2f}%，共享组平均完成{mean('freight_shared'):.2f}个货运订单。每例平均有{mean('pax_unique'):.3f}名乘客仅在载客组获服务，{mean('shared_unique'):.3f}名仅在共享组获服务。共同完成乘客中，共享减仅载客的平均上车延后为{interval('common_pickup')}分钟，在途时间差为{interval('common_ride')}分钟。先按场景取共同乘客的第90百分位数，再跨场景平均，上车延后由{mean('pax_pickup_p90'):.2f}增至{mean('shared_pickup_p90'):.2f}分钟，在途时间由{mean('pax_ride_p90'):.2f}增至{mean('shared_ride_p90'):.2f}分钟。上车延后自预约窗下界计至取件服务开始；数据未记录乘客实际到站时刻。场景服务率、共同乘客时间和单侧服务人数分别对应不同分母。
"""
(HERE/"RESULTS.md").write_text(s)
