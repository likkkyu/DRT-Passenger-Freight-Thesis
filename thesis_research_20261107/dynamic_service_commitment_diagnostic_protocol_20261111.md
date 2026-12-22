# 首次服务承诺轨迹诊断协议（运行前冻结，2026-11-11）

## 1. 目的与地位

本诊断回答：D2-MP相对D1产生的送达迟到，是订单接受时已经预计迟到，还是接受后的活动插单/多计划池刷新继续推迟了已承诺订单。它是方法开发诊断，不承担完成量优越性的确认性检验，也不改变既有32例正式主结论。

## 2. 诊断实现验收

在正式诊断前必须同时满足：

1. `check_dynamic_suffix_cases.py`、`check_dynamic_events.py`和`check_dynamic_suffix_replay.py`通过；
2. 诊断证书只新增节点到达时刻，不进入可行性或排序；
3. 1例D2-MP冒烟中每个完成订单恰有一个首次承诺、一个取件实现和一个送达实现；
4. 用相同实例关闭诊断后，业务事件日志逐字节相同，除墙钟统计和`commitment_trace`外的逐行字段完全相同；
5. 两个冒烟目录只证明仪器语义，不进入效应分析。

## 3. 冻结实例与因素

- N=50；
- 8个全新共同实例，`case_seed=6412088`；
- 实例须与项目内全部既有`cases.pt`及两份历史N50共同数据逐例指纹不重合；
- 50%动态订单，客货分层抽取；
- 名义提前量60–150分钟，`release_scale=1`；
- 5辆实体车；
- 45分钟答复窗口；
- `hold_50`接单；
- `earliest`调度；
- 硬4、5分钟返场周转、最多9趟和现有全部物理语义不变；
- D1：`insertion`，计划池1；
- D2-MP：`resequence`，计划池4。

## 4. 冻结命令

D1先生成共同实例：

```bash
/opt/anaconda3/bin/python3 thesis_research_20261107/dynamic_pilot.py \
  --output thesis_research_20261107/dynamic_service_commitment_d1_v1 \
  --scope "Service-commitment mechanism diagnostic; descriptive, not confirmatory." \
  --admissions hold_50 --cases 8 --case-seed 6412088 \
  --dynamic-shares 0.5 --caps 5 --answer-windows 45 \
  --policies insertion --plan-pool-size 1 --scheduling earliest \
  --release-scale 1 --lead-min 60 --lead-max 150 \
  --commitment-diagnostics
```

D2-MP复用字节相同实例：

```bash
/opt/anaconda3/bin/python3 thesis_research_20261107/dynamic_pilot.py \
  --output thesis_research_20261107/dynamic_service_commitment_d2_v1 \
  --scope "Service-commitment mechanism diagnostic; descriptive, not confirmatory." \
  --admissions hold_50 --cases 8 --case-seed 6412088 \
  --cases-file thesis_research_20261107/dynamic_service_commitment_d1_v1/cases.pt \
  --dynamic-shares 0.5 --caps 5 --answer-windows 45 \
  --policies resequence --plan-pool-size 4 --scheduling earliest \
  --release-scale 1 --lead-min 60 --lead-max 150 \
  --commitment-diagnostics
```

若任一运行失败，保留目录和错误，不覆盖重跑；修复后新建版本目录并修订协议。

## 5. 冻结指标

以每个动态已接受订单为单位：

- 首次承诺取件开始(widehat P_i^0)和送达到达(widehat D_i^0)；
- 实际取件开始(P_i)和送达到达(D_i)；
- 正向承诺变化(U_i^P=\max(0,P_i-\widehat P_i^0))、(U_i^D=\max(0,D_i-\widehat D_i^0))；
- 是否超过业务数值容差0.006分钟；
- 绝对送达迟到及接受时预计送达迟到；
- 首次由`active_acceptance`或`background_pool_refresh`造成的正向预测变化；
- 接受后主计划更新次数。

每种方法报告：

1. 动态已接受订单中(U_i^P,U_i^D>0.006)的比例；
2. 正向变化的均值、P50、P95和最大值；
3. 最终迟到订单分为“接受时已预计迟到”“接受后才变迟到”“始终未预计迟到”三类；
4. 活动接受与后台刷新分别造成的正向更新数及涉及订单数；
5. 每例完成量、动态完成、活动插单、总迟到和算法时间作为上下文。

只报告8例均值和逐订单描述，不计算确认性p值。D2-MP−D1可报告配对点差，不给出小样本区间作为主张。

## 6. 预先冻结的机制门

若D2-MP中超过5%的动态已接受订单出现(U_i^D>0.006)分钟，或其正向(U_i^D)的P95超过2分钟，则进入D2-MP-CG承诺护栏开发；否则不增加硬护栏，只考虑新订单迟到优先排序消融。

阈值是开发分流规则，不是现实行业服务标准。无论结果方向如何均保留并报告；不得换种子、删订单或调阈值追求触发。

## 7. 停止与资源规则

- 诊断解析或承诺记录不完整则停止，不插补。
- 若诊断业务日志未通过独立审计则停止。
- 当前预计为CPU分钟级任务，不租GPU。
