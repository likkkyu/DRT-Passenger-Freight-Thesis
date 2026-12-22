# 深圳真实路网低碳反事实实验计划

## Material Passport

- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: plan
- Origin Date: 2026-11-19
- Verification Status: UNVERIFIED（实验完成后更新）
- Version Label: low_carbon_counterfactual_v1

## 研究问题

在同一批深圳福田—罗湖道路网络和N50客货取送请求上，客货运力共享相对“乘客运输与城市货运分开组织”能否减少系统车辆公里、牵引用电与位置法间接二氧化碳排放？

## 对照设计

- **协同情景**：冻结的三训练种子神经构造 + 每实例3 s LNS；先在实例内对三个训练种子取均值。
- **分开情景**：同一实例拆为乘客子问题和货物子问题，分别运行严格插入 + 每子问题3 s LNS。
- 两个子问题均保留原始道路矩阵、时间窗、服务时长、容量、取送先后、运营时段、3 h单趟上限和每趟至少完成4单约束。
- 分开情景每实例获得总计6 s LNS预算，协同情景为3 s；该设置偏向分开情景，避免因计算预算不足夸大共享收益。
- 主分析使用相同电动车基准能耗模型，隔离路线组织和运力共享效应；货运车型能耗强度与电网因子在固定路线下另做情景敏感性。

## 主要指标

1. 系统总车辆公里（VKT）；
2. 货车派遣车次等价量；
3. 系统总派遣车次；
4. 牵引用电量（kWh）；
5. 广东位置法间接排放（kgCO2，0.4419 kgCO2/kWh）；
6. 单个完成订单电耗和排放；
7. 乘客、货物及总服务率；
8. 乘客迟到与货物迟到成本，作为服务质量护栏。

## 统计单位与推断

- 独立统计单位：128个冻结道路场景，而不是订单或路线节点。
- 配对差：分开情景减协同情景；正值表示共享节约。
- 不确定性：实例级配对Bootstrap 95%区间，10,000次重采样，固定种子20261119。
- 若两情景服务覆盖不同，里程和能耗须与完成订单数共同解释，并补充单位完成订单指标。

## 主张边界

- “货车资源节约”主报告货车派遣车次和货车VKT，不将车次直接写成永久减少的物理车辆数。
- 深圳道路网络为真实OSM路网，订单和时间窗为受控半合成需求。
- 碳排为运营阶段购入电力的位置法间接CO2，不是全生命周期CO2e。
- 固定路线敏感性用于检验参数稳健性，不等同于具体车型实测。

## 执行

```bash
/opt/anaconda3/bin/python experiments/shenzhen_low_carbon_20261119/run_counterfactual.py \
  --lns-seconds 3 \
  --max-minutes 35 \
  --output experiments/shenzhen_low_carbon_20261119/results_v1

/opt/anaconda3/bin/python experiments/shenzhen_low_carbon_20261119/analyze_and_plot.py \
  --results experiments/shenzhen_low_carbon_20261119/results_v1
```

