## Material Passport

- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: corrective reproducibility run
- Origin Date: 2026-11-09
- Verification Status: FROZEN BEFORE CORRECTIVE RUN
- Scope: hard-four enforcement in intermediate versus final D3 states

# D3硬4中间态修正复跑协议

小规模两车精确参考发现，原D3在源车移出一单后、尚未把新单补回源车之前，就要求中间态满足逐趟至少4单。这错误排除了“源车移出旧单、目标车接旧单、源车接新单”的最终合法一换一方案。逐趟硬4应施加于最终候选路线，不应施加于搜索中间态。

修正规则：源车临时移出订单时仅以`minimum_orders=1`检查物理可执行性；若新单补回源车，则最终源车按硬4检查；若新单也进入目标车，则源车移出后必须独立按硬4检查。已取订单、冻结下一站和所有其他约束不变。

复跑保持`dynamic_d3_external_protocol_20261109.md`的16个实例、种子、释放时刻、5辆车、45分钟答复、`hold_50`、计划池4及D2对照完全不变。旧目录`dynamic_d3_external_validation_v1`作为偏保守实现证据保留；修正结果写入新目录，不覆盖旧结果。

同时新增非业务日志计时旁路，报告每次有效决策调用及跨车升级调用的均值、P95和最大墙钟时间。计时数据不进入事件日志，不参与路径选择，独立事件审计语义不变。

判定：以修正复跑结果替代旧D3效果估计；若D2共同基线完成量发生变化，视为非D3代码路径被意外影响并停止解释。
