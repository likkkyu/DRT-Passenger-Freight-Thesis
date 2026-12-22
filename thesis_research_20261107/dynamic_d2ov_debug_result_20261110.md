# D2-OV逐车后备机制调试结果

## Material Passport

- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: run + validate
- Origin Date: 2026-11-10
- Verification Status: VERIFIED DEVELOPMENT RESULT
- Version Label: dynamic_d2ov_debug_v2_corrected
- Scope: post-hoc mechanism debugging on reused cases; no effect claim

## 结论

D2-OV在确定性两车见证中修复了旧D2-O的激活尺度错位，但在固定的三个开发实例中仍未产生任何可行候选。按运行前门槛，该分支停止，不进入全新实例外部验证，也不继续换种子或扩大在载送达邻域。

这一区分很重要：局部精确结果证明D2的邻域不是完备的；本次端到端调试则表明，这类遗漏在所用真实动态轨迹中没有形成可观测的在线候选。前者适合作为算法边界分析，后者不支持把在载送达重排升格为主方法。

## 文献定位

Alonso-Mora等（2017，[DOI 10.1073/pnas.1611675114](https://doi.org/10.1073/pnas.1611675114)）先生成车辆级可行请求/行程关系，再执行车队级trip-vehicle assignment；Ackermann与Rieck（2025，[DOI 10.1007/s00291-025-00809-y](https://doi.org/10.1007/s00291-025-00809-y)）在动态请求到达时搜索当前可行计划池，并禁止车辆离开上一节点后改变下一节点；Coslovich等（2006，[DOI 10.1016/j.ejor.2005.02.038](https://doi.org/10.1016/j.ejor.2005.02.038)）把途中路线扰动与实时插入分阶段执行。

这些原始研究支持“车辆级候选生成—车队级选择”和冻结下一操作的算法结构，但没有提供D2-OV在本研究硬4、客货双容量和多趟周转场景中的效果保证。

## 正确性证据

固定两车见证取自已独立核验的局部精确覆盖状态：同一实例、同一新订单50下，车辆3有1个D2候选，车辆4的D2候选为0但D2-O候选为1。旧全局后备因为车辆3可行而不会搜索车辆4；D2-OV则同时保留两车候选。车辆4的候选属于完整小后缀精确可行集合。

此外：

- 三个唯一精确遗漏状态仍全部由单在载送达重插恢复；
- D1/D2后缀、动态事件和两车精确参考回归全部通过；
- 接受日志与计时记录能区分普通D2和车辆级D2-O；
- 原D2在六个相同输入上的事件轨迹与修改前冻结结果逐事件一致。

证书见`dynamic_vehicle_onboard_resequence_cases_v1.json`和`dynamic_onboard_relocation_cases_v1.json`。

## 调试运行与修正

调试复用`dynamic_d2o_preflight_v1/cases.pt`的3个实例，比较5/6辆下的D2-MP和D2-OV，共12行。复用是有意的：这是看过旧D2-O结果后的机制调试，不用于效果推断。

第一版实现错误地对没有在载订单的车辆也调用空算子。该偏差不改变路线、接受或完成量，但膨胀调用次数和时间；目录`dynamic_d2ov_debug_v1`已明确标记被取代。修正为“本车D2为空且存在在载订单”后，在新目录`dynamic_d2ov_debug_v2_corrected`用完全相同输入复算。

## 修正版结果

| 实例 | 车辆 | D2完成 | D2-OV完成 | 逐车后备 | 可行调用 | 候选 | D2-O接受 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 5 | 37 | 37 | 715 | 0 | 0 | 0 |
| 0 | 6 | 38 | 38 | 462 | 0 | 0 | 0 |
| 1 | 5 | 39 | 39 | 714 | 0 | 0 | 0 |
| 1 | 6 | 42 | 42 | 549 | 0 | 0 | 0 |
| 2 | 5 | 37 | 37 | 827 | 0 | 0 | 0 |
| 2 | 6 | 43 | 43 | 506 | 0 | 0 | 0 |

合计3,773次有在载订单的车辆级后备，仍没有可行候选。D2-OV与当前D2的六对事件轨迹逐事件相同；当前D2又与修改前冻结D2逐事件相同。12/12行通过独立事件审计及运行时源码快照复核。

最大车辆级后备时间0.118秒，最大整例28.75秒，运行门通过；可行候选门和实际接受门均失败。因此`external_validation_authorized=false`。

## 对论文方法线的影响

1. D2-MP继续作为主方法：正式32例和动态程度×紧迫度稳健性已经提供独立、正向且可复核的证据。
2. D2-O/D2-OV作为边界分析和负结果保留：它说明局部可行域仍可扩大，但在开发轨迹中没有端到端识别力。
3. 不把局部精确覆盖率解释为全局在线最优率，也不把三个局部遗漏写成一个有效的新在线策略。
4. 下一项更有价值的工作是建立全时域完美信息参考或上界，用于分离“在线信息损失”与“D2搜索邻域损失”，而不是继续扩大罕见的在载送达算子。

## 可复算入口

```sh
python thesis_research_20261107/check_dynamic_vehicle_onboard_resequence.py
python thesis_research_20261107/check_dynamic_onboard_relocation.py
python thesis_research_20261107/verify_dynamic_pilot.py thesis_research_20261107/dynamic_d2ov_debug_v2_corrected
python thesis_research_20261107/analyze_dynamic_d2ov_debug.py thesis_research_20261107/dynamic_d2ov_debug_v2_corrected
```

机器分析见`dynamic_d2ov_debug_analysis_v2_corrected.json`。当前仍是串行CPU工作，不需要GPU。
