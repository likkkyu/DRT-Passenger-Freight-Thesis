# 动态程度 × 紧迫度稳健性协议

## Material Passport

- Origin Skill: experiment-agent
- Origin Mode: plan
- Origin Date: 2026-11-09
- Verification Status: FROZEN BEFORE EXECUTION
- Version Label: dynamic_robustness_v1
- Scope: descriptive robustness study; not a second confirmatory primary test
- Execution: serial CPU; no GPU

## 目的与文献依据

正式主试验固定50%动态比例和60–150分钟名义提前量。该单一层不能判断D2相对D1的收益是否依赖信息揭示结构。Larsen等（2002）与Pillac等（2013）支持用在线订单占比描述部分动态程度；van Lon等（2016）要求把事件动态性与服务紧迫度分开。本协议因此正交改变动态比例和提前获知区间。

## 冻结设计

- 16个全新N50共同实例，种子`99111007`。
- 动态比例：25%、50%、75%。客运与货运分别按同一冻结随机顺序选择预约订单；随动态比例增加，预约集合嵌套缩小。
- 紧迫度代理：名义提前获知区间30–90分钟（短提前、高紧迫）和60–150分钟（长提前、低紧迫）。上界由最迟取件时刻截断，释放严格晚于开场。
- 车队上限：5、6；答复窗口固定45分钟。
- 方法：D1-E（保序插入、池1）与D2-E（有限一对重排、池4）。
- 调度固定earliest；MDW和D3不进入，避免把路线效应与已确认较弱的调度/跨车效应混合。
- 接单控制`hold_50`；返场周转5分钟；每趟最终客货合计至少4单；已取订单原车送达；冻结已执行部分和实际下一操作。
- 四个运行组共用字节完全相同的`cases.pt`；后续组通过`--cases-file`读取首组实例。
- 每个运行组96行，合计384行。

## 冻结响应与对比

首要描述响应为完成订单数。每个`提前量×动态比例×车数`层保存16个D2-E−D1-E配对差、均值、中位数、胜/平/负及10,000次实例级百分位自助95%区间。

次要响应包括客运/货运完成数、趟数、算法时间、单次决策尾部，以及：

1. 同一方法、动态比例和车数下，长提前减短提前的配对差；
2. 同一提前量和车数下，D2−D1随动态比例的描述性变化；
3. `(D2−D1)_长提前 − (D2−D1)_短提前`交互；
4. 每层实际提前量`pickup_latest − release`的最小值、25/50/75分位数、均值和最大值；
5. 动态订单数及释放不晚于开场后0.01分钟的订单数。

所有区间均为描述性且不作多重校正。禁止从区间挑选新的“首要层”，禁止将本16例稳健性研究写成第二次确认性检验。

## 完整性与停止规则

- 384行全部由独立事件审计器回放；四组实例、预约集合、相应层释放与截止必须一致。
- 首个实例包须与运行前全部既有`cases.pt`及两份历史N50数据无任何物理实例重合。
- 每组保存源码快照、协议、事件日志和哈希；分析器使用按估计量SHA-256派生的独立自助随机流。
- 单组硬超时30分钟；除硬超时外不自动终止。崩溃不自动重试，失败目录保留。

## 冻结命令模板

```sh
python thesis_research_20261107/dynamic_pilot.py --scope "Descriptive dynamism-urgency robustness study; not confirmatory." --output <output> --cases 16 --case-seed 99111007 [--cases-file <common_cases>] --dynamic-shares 0.25 0.5 0.75 --caps 5 6 --answer-windows 45 --policies <insertion-or-resequence> --admissions hold_50 --plan-pool-size <1-or-4> --scheduling earliest --lead-min <30-or-60> --lead-max <90-or-150>
```
