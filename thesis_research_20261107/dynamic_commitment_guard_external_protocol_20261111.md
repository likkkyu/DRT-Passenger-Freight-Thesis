# D2-MP-CG首次承诺护栏外部验证协议（运行前冻结，2026-11-11）

## 1. 验证问题

3例开发门表明，零恶化首次承诺护栏能把实际取送偏移压到数值误差内，但三例完成量分别下降6、4、3单。外部验证不以“证明护栏提高完成量”为目标，而回答两个并列问题：

1. D2-MP-CG能否在全新实例上持续实现已接受订单首次取送承诺零恶化；
2. 为此损失多少动态完成量和活动车次插单能力。

无论完成量方向如何均保留结果。不得因3例开发结果较差而更换容差、排序、种子或方法定义。

## 2. 冻结方法差异

- D2-MP：现有有界旧订单重排、四计划池和返场—柔性距离排序；
- D2-MP-CG：只增加首次承诺护栏，其他设置与D2-MP相同；
- 容差：0.006分钟；
- 未取已接受订单：保护首次取件开始和首次送达到达；
- 已取订单：只保护首次送达到达；
- 主计划、活动接单候选和全部计划池替代方案使用同一账本；
- 新订单按选中主计划建立承诺后，计划池立即二次过滤；
- 不加入新订单迟到优先排序。

## 3. 冻结实例与运行设置

- N=50；
- 16个全新共同实例；
- `case_seed=6412216`；
- 50%动态订单，客货分层抽取；
- 动态提前量60--150分钟，`release_scale=1`；
- 5辆实体车，45分钟答复窗口；
- `hold_50`接单；
- `earliest`调度；
- 硬4、5分钟返场周转、最多9趟及现有全部物理语义不变；
- 两种方法均使用`resequence`和计划池4；
- CPU顺序运行。

基线先生成共同实例：

```bash
python thesis_research_20261107/dynamic_pilot.py \
  --output thesis_research_20261107/dynamic_commitment_guard_external_d2_v1 \
  --scope "External validation of first-promise guard tradeoff; D2-MP baseline." \
  --admissions hold_50 --cases 16 --case-seed 6412216 \
  --dynamic-shares 0.5 --caps 5 --answer-windows 45 \
  --policies resequence --plan-pool-size 4 --scheduling earliest \
  --release-scale 1 --lead-min 60 --lead-max 150 \
  --commitment-diagnostics
```

护栏复用字节相同实例：

```bash
python thesis_research_20261107/dynamic_pilot.py \
  --output thesis_research_20261107/dynamic_commitment_guard_external_cg_v1 \
  --scope "External validation of D2-MP-CG first-promise guard tradeoff." \
  --admissions hold_50 --cases 16 --case-seed 6412216 \
  --cases-file thesis_research_20261107/dynamic_commitment_guard_external_d2_v1/cases.pt \
  --dynamic-shares 0.5 --caps 5 --answer-windows 45 \
  --policies resequence --plan-pool-size 4 --scheduling earliest \
  --release-scale 1 --lead-min 60 --lead-max 150 \
  --commitment-diagnostics --commitment-guard \
  --commitment-tolerance 0.006
```

## 4. 冻结结局

### 4.1 首要安全与机制结局

1. 接受后取消、漏送、已取原车违反、硬4违反均为0；
2. D2-MP-CG中实际取件或送达超过首次承诺0.006分钟的订单数为0；
3. 护栏在活动候选、计划池二次过滤或后台刷新中至少一次真实触发；
4. 两组16行均通过归档源码独立审计。

### 4.2 主要权衡结局

以16个共同实例报告D2-MP-CG减D2-MP的：

- 总完成量、动态完成量；
- 活动车次插单数；
- 乘客与货物完成量；
- 总距离、空驶距离、单位完成距离；
- 最终送达迟到；
- 已接受订单答复时间；
- 算法时间和最大单次决策时间。

完成量、动态完成和活动插单报告逐实例差、均值、胜/平/负和固定种子实例级百分位自助区间；其余为描述性点态区间。不计算事后加权福利分数，不把16例解释为行业服务阈值标定。

自助法固定为10,000次实例级成对重采样，主种子20261111；每个指标使用由“主种子+指标名”SHA-256导出的独立随机流。

### 4.3 护栏强度描述

分别报告活动候选、建立新订单承诺后的计划池、后台刷新中：检查数、过滤数和过滤比例；区分取件、送达及在载送达违反。计数是枚举尝试数，会随事件重复，不解释为独立订单数。

## 5. 通过、停止与解释

- 若任何业务审计或承诺安全结局失败，停止效果解释并保留失败目录；
- 若最大单次决策超过5秒，停止“秒级响应”表述，但仍报告可审计结果；
- 若护栏零触发，不能声称机制有效；
- 若完成量明显下降，结论是“精确首次承诺与实时插单存在结构性权衡”，不是护栏失败后调参；
- 只有在本外部验证完成后，才讨论较宽承诺窗口或分层承诺作为新的、明确区分的方法，不回写本次零恶化定义。

## 6. 计算资源

开发门最大单次决策0.127秒，外部验证预计为CPU分钟级。当前不需要GPU。
