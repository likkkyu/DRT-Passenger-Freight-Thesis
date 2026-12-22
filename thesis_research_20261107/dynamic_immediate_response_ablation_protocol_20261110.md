# 动态插单立即答复消融协议

日期：2026-11-10。状态：运行前冻结。性质：复用正式32例的事后描述性消融，不属于新的确认性试验。

## 1. 研究问题

正式主实验采用共同的`hold_50`接单层：场站可随时用可见订单组成合法硬4新趟，剩余pending订单到答复窗口中点才允许进入活动车次。该设计用于缓解不可撤销接单的机会成本，但“实时插单”容易被误读为请求释放后立即作出接受/拒绝并更新路线。

本消融回答：在取消中点等待、采用“当前可行即接受”的`immediate`规则时，D1和D2-MP还能完成多少活动车次插单？D2-MP相对D1的后缀搜索收益是否仍存在？立即答复对完成量和订单去向的代价是什么？

## 2. 冻结设计

- 物理实例：复用正式确认共同`cases.pt`，SHA-256必须为`a852d8b9bfbac56182654734f199f45c9c4ab5f6cad713f355a1aa1aa1f4665e`。
- 每个方法32个N50实例，50%动态订单，动态提前量60—150分钟，车辆5/6，答复窗口15/45分钟。
- 路线层：D1=`insertion`、计划池1；D2-MP=`resequence`、计划池4。
- 接单层：`immediate`；调度层：`earliest`；返场周转5分钟；逐趟客货合计至少4单。
- 已取订单原车送达，已执行前缀和实际下一操作冻结；其余物理约束与正式确认试验完全一致。
- D0不重跑：`locked`不能向活动车次插单，立即/等待差异会混合场站批处理顺序，且不回答D2相对D1的实时后缀问题。

输出目录固定为：

- `dynamic_immediate_response_d1_v1`
- `dynamic_immediate_response_d2_v1`

## 3. 预先指定比较

主层仍为5辆、45分钟。全部结果均为描述性：

1. 同一`immediate`接单层下D2-MP−D1的总完成量、动态完成量和活动车次插单数；
2. D1-immediate−D1-hold_50与D2-immediate−D2-hold_50的完成量、动态完成量、场站成团和活动插单；
3. 动态接受响应时间、释放时即接受比例、接受至取件/送达时间；
4. 总距离、空驶、单位完成距离、迟到和算法墙钟；
5. 四个车队×答复窗口层全部列出，不只报告主层。

以实例为配对单位，报告均值差、10,000次百分位自助95%点态区间和正/零/负计数，种子固定为20261110。区间未作多重校正，不改变正式`hold_50`首要比较。

## 4. 解释规则

- `immediate`表示当前已有可行完整证书时立即接受，不表示所有请求释放时都可立即接受；暂时不可行的请求仍可保持pending直至后续事件或截止。
- 因`immediate`和`hold_50`还改变场站批处理与活动插单的先后顺序，两者差异解释为完整接单政策差，而不是孤立的等待分钟因果效应。
- 若D2-MP−D1在立即答复下为零或负，直接报告路线邻域收益依赖接单时机，不换种子、不修改阈值、不把`hold_50`包装成“实时立即答复”。
- 即使立即答复表现更差，也不否定动态性；它说明在线承诺时机是实时插单系统的一部分。

## 5. 强制验证

1. 运行前执行既有事件、后缀与审计回归；失败则不启动实验。
2. 两组共同实例、释放时刻、答复截止和预约订单集合逐项一致，并与正式`hold_50`行一致。
3. 每行事件日志由`audit_dynamic_events.py`独立回放；源码快照及输入哈希归档。
4. 重算完成量、客货分项、拒绝、车次和答复指标，与归档汇总一致。
5. 使用既有插单分析语义重建活动车次、冻结操作和物理子阶段；所有接受订单最终送达。
6. 分析器连续两次运行输出JSON字节完全一致。

## 6. 运行命令

```bash
/opt/anaconda3/bin/python3 thesis_research_20261107/dynamic_pilot.py \
  --scope "Post-hoc immediate-response ablation on formal common cases; descriptive only." \
  --output thesis_research_20261107/dynamic_immediate_response_d1_v1 \
  --cases-file thesis_research_20261107/dynamic_factorial_confirmation_d0_earliest_v1/cases.pt \
  --dynamic-shares 0.5 --caps 5 6 --answer-windows 15 45 \
  --policies insertion --admissions immediate --plan-pool-size 1 \
  --scheduling earliest --lead-min 60 --lead-max 150

/opt/anaconda3/bin/python3 thesis_research_20261107/dynamic_pilot.py \
  --scope "Post-hoc immediate-response ablation on formal common cases; descriptive only." \
  --output thesis_research_20261107/dynamic_immediate_response_d2_v1 \
  --cases-file thesis_research_20261107/dynamic_factorial_confirmation_d0_earliest_v1/cases.pt \
  --dynamic-shares 0.5 --caps 5 6 --answer-windows 15 45 \
  --policies resequence --admissions immediate --plan-pool-size 4 \
  --scheduling earliest --lead-min 60 --lead-max 150
```

当前实现为串行CPU后缀枚举。本消融不训练模型，也没有适合GPU的批量张量计算；无需租赁GPU。
