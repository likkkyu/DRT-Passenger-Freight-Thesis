> **用户已明确：每趟客货合计至少完成4单是硬约束，最后一趟无例外。** 本报告此前将其作为构造目标的可行性分类已被更正；含不足4单车次的方案不能作为完全可行结果。原始数值保留，严格重分类及新模型见 `experiments/min_dispatch_hard_20261106/`。

# 谁需要修复：DRL、SA/GA与MILP调用链复核

## 结论

当前优先修复的是DRL、论文版SA、论文版GA共用的状态环境`StateMCVRPPDTW.get_mask()`中的候选派遣时钟。不是已经证实注意力网络/强化学习公式错误，也不是SCIP/Gurobi优化器本身错误。不同算法均调用这段代码，不能只修DRL而继续沿用旧SA/GA搜索结果作新版本对比。

本次仅代码审阅及实际单实例入口探针；没有改生产文件，没有重训，没有运行新SA/GA搜索预算或新的正式比较。

## 机器证据

`algorithm_call_chain_audit_v1/report.json`记录：

- 根目录与冻结snapshot内的state、problem、baseline_utils、attention_model、SA、GA六文件SHA256逐一相同。
- 六个正式训练运行manifest所记录的state源码hash均为bb5668b2aa65c70558293b61fe9d596f942fd827207c023a15e8f57b00f90e96，与当前状态文件相同。问题存在于六模型训练使用的环境源码，而不仅是新SCIP比较脚本。
- 实际运行一个已冻结learned1234模型的一例CPU前向，捕获106次共享get_mask调用。
- 实际执行隔离修复SA的一次候选评分，捕获54次共享get_mask调用。
- 实际执行GA的一次染色体评分，捕获55次共享get_mask调用。
- 三入口初始状态都在10点、车场，均屏蔽了同一晚时窗节点1。这些调用数只是单实例诊断轨迹，不是算法性能或独立实验重复。

## 真实调用链

DRL：`AttentionModel._inner` → `MCVRPPDTW.make_state` → `StateMCVRPPDTW.initialize` → `_get_log_p` → `state.get_mask` → 选动作 → `state.update`。

论文版SA：`confirmation.py` → `CachedSA` → `PilotSA` → `FixedTwoOptSA` → 原SA `evaluate_cost` → `baseline_utils.evaluate_order_routes(semantic_mode='drl_aligned')` → `evaluate_order_routes_mask_replay` → `state.get_mask(skip_pickup_commitment=False)`。

论文版GA：`CachedGA` → `PilotGA` → 原GA `evaluate_chromosome` → 同一个`evaluate_order_routes` → 同一个mask replay → 同一个`state.get_mask`。

SA/GA遗留的legacy模式另有执行路径，不能把本结论笼统扩展为仓库里所有历史模式；本结论针对当前共同正式比较采用的drl_aligned协议。

## 具体不一致

`state_mcvrptw_v2.py:2029`在车场将候选trip_start设为current_time，通常为10点；2114行把候选返场时间减去该起点，与3小时比较。2563—2569行的实际update却按`max(current_time, pickup_earliest-travel)`设置派遣起点。成本v4及SCIP也按实际候选出发计时。因此前瞻误把车场等待加入单趟时间，与真正执行含义冲突。

前轮32个实际反例及候选局部时钟验证已保存；32/32个首次被禁止动作均在车场，修正该候选出发时钟后恢复可用。这是可复现的环境问题，不是仅从算法成绩反推的猜测。局部验证不等于已实现全局修复或修复版模型100%服务。

## 各部分应如何处理

|部分|当前已确认的问题|处理范围|
|---|---|---|
|共享State环境|候选前瞻与真实出发时钟不一致|隔离修复候选级时钟；保持已有在途trip_start，不关闭完成承诺检查|
|DRL网络与权重|未证实encoder、attention或梯度公式本身错误；权重是在旧环境下学习的|先保留权重；修复后开发集CPU复评，不承诺无需重训|
|当前论文SA|共享状态评分受影响；独立two_opt问题已在论文入口修复|环境修复后重新搜索，不能只给旧最优路线重计价|
|当前论文GA|共享状态评分受影响|环境修复后重新搜索；本轮没有证明交叉/变异算子存在另一项错误|
|根目录旧SA|two_opt仍会丢掉单订单路线|不要直接用根目录原算子替换当前论文FixedTwoOptSA；需合并修复时单独回归|
|旧gurobi.py建模|强制全访问；送达窗硬化；cost只平均能耗+派遣；3小时约束未完整建模，未显式覆盖当前乘车限制|不同问题的旧建模；不直接作为当前论文等价MILP参照。问题不在Gurobi优化器算法本身|
|新SCIP与插入|不调用共享get_mask，按实际派遣起点检查物理约束；当前32例方案核验有效|保留现有路线/成本/上下界；不宣称15秒目标已最优。若未来有营业结束后时窗的可拒订单，需将未接受节点时间约束条件化|
|4单构造门槛与数值容差|算法内部额外门槛/不同数值边界，独立于计时问题|各自记录，不能偷偷与计时修复合并改变业务定义|

## SA two_opt的再验证

输入`[[0],[1,2],[3]]`，根目录原two_opt输出`[[2,1]]`；当前论文使用的隔离FixedTwoOptSA输出`[[0],[2,1],[3]]`。原算子会丢失0、3订单，隔离版保留订单集合。此项是此前已修复并用于论文比较的独立问题，不应误报为当前又新发现、又要求重跑的同一问题。

## 最低成本后续顺序

1. 冻结环境及结果，建立候选派遣时钟隔离补丁及边界回归。
2. 先修共享环境，不同时改网络结构、搜索算子、权重、4单业务定义或惩罚系数。
3. 现有六个checkpoint在开发数据CPU复评；可行动作集变化不保证贪心表现单调改善，凭独立审计与实际结果决定后续。
4. SA/GA共同评分发生变化后，以原配置重新搜索；旧结果保留为旧版本，不混为修复版对照。
5. 物理约束和目标不变时，已有SCIP/插入可行路线仍可重放复用，不必无条件再次优化。最终冻结后另用独立共同确认数据。
6. 开发复评若显示旧权重适应不足，再设计对称、有限预算的微调或重训；当前不依据这一次探针直接启动GPU训练。
