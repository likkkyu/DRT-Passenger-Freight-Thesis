## Material Passport

- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: exploratory mechanism screening
- Origin Date: 2026-11-09
- Verification Status: FROZEN BEFORE RUN
- Scope: earliest-service versus modified dynamic wait under D2-MP

# Modified Dynamic Wait机制筛选协议

- 实例：3个新N50实例，种子92110941；仅用于机制筛选。
- 请求：50%动态，60–150分钟提前量，`hold_50`。
- 因素：车队5/6辆，答复窗口15/45分钟。
- 共同方法：D2有界一对重插、请求间后台计划池4、硬4单、5分钟周转、冻结实际正在执行的下一站、已取原车送达。
- `earliest`：服务完成或车次开始后立即驶向当前计划下一站，早到则在下一站等待。
- `mdw`：若延迟离开当前节点仍能保持当前计划的下一站服务开始时刻，则在当前节点等待；等待期间下一站尚未冻结，后缀变化时重新计算出发时刻。
- 主要机制指标：MDW−earliest完成量配对差和胜/平/负。
- 次要指标：客货分项、主动等待分钟、答复时间、整例及单次决策耗时。
- 解释边界：MDW改变请求到达时的车辆可调整状态，因此不保证逐例支配；3例不作统计推断。
- 计算：CPU；无GPU需求。
