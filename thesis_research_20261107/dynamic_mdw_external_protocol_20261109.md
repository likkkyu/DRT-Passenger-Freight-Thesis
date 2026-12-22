## Material Passport

- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: preregistered external method validation
- Origin Date: 2026-11-09
- Verification Status: FROZEN BEFORE RUN
- Scope: modified dynamic wait versus earliest-service scheduling

# MDW外部验证协议（运行前冻结）

- 性质：调度机制外部验证，不是论文最终确认性试验。
- 实例：16个全新N50实例，种子93110957；运行后与此前全部实例文件做物理指纹去重。
- 请求：50%动态，动态提前量60–150分钟，`hold_50`。
- 车队：5辆、6辆，分别报告。
- 答复窗口：15分钟。45分钟因3例筛选信号弱，仅保留为后续敏感性，不进入本轮。
- 路径层：D2有界一对旧未取订单重插、计划池4、硬4单、5分钟周转、冻结实际正在执行的下一站、已取原车送达。
- 对照：`earliest`立即驶向当前下一站并在目的节点早到等待；`mdw`把不改变下一站原服务开始时刻的等待移到当前节点，等待期间下一站仍可随新请求重优化。
- 主要比较：每个车队层内MDW−earliest完成订单数的配对均值、胜/平/负和10,000次实例级百分位自助95%区间。
- 次要指标：客货分项、主动等待分钟、答复时间、整例算法时间、单次决策P95与最大值。
- 完整性：两种调度使用完全相同的物理实例与释放时刻；所有日志独立重放；过期计划在每个决策时点重新回放并淘汰。
- 判定：正均值且负例少、计算尾部远低于15分钟时，MDW可进入主方法候选；区间跨零时仍按条件性调度扩展表述。
- 计算：CPU；无需GPU。
