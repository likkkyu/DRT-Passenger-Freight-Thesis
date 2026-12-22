## Material Passport

- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: post-hoc analysis protocol frozen before implementation
- Origin Date: 2026-11-10
- Verification Status: EXECUTED AS FROZEN; results in `dynamic_operational_metrics_result_20261110.md`
- Inputs: five archived `dynamic_factorial_confirmation_*_v2` experiment groups

# 动态正式实验运营指标事后分析协议

## 1. 目的与边界

本分析回答D2-MP的完成量提升是否伴随额外里程、空驶或迟到代价。它只读取正式确认实验已保存的`cases.json`、`rows.jsonl`和事件日志，不重跑模拟器、不改变路线、不重新选择实例，也不改变原首要估计量。

分析覆盖32个共同N50实例、5/6辆车、15/45分钟答复窗及D0-E、D1-E、D2-E、D1-W、D2-W，共640行。主对比仍为5辆、45分钟、D2-E−D1-E；其余层为描述性。

## 2. 路段与载荷状态

每条`leg_start`记录形成从当前节点到冻结下一节点的执行路段；每条`return_leg_start`形成当前位置到场站的返场路段。距离必须使用归档实例的同一距离矩阵，禁止按事件时间或坐标另行近似。

以路段开始瞬间的物理在载订单集合分类：

- 空驶：车上没有任何已取未送订单；包括去往首个取件点和完成最后送达后的返场；
- 仅载客：至少一名乘客在途且无货物在途；
- 仅载货：至少一件货物在途且无乘客在途；
- 客货混载：乘客与货物均在途。

四类距离之和必须逐行等于总执行距离。不能把“已经接受但尚未取件”视为在载，也不能用计划后缀而非实际事件确定载荷。

## 3. 指标定义

对每个实例×方法×实验层计算：

1. `total_distance`：全部实际执行路段距离之和；
2. `empty_distance`与`empty_share`：空驶距离及其占总距离比例；
3. `passenger_only_distance`、`cargo_only_distance`、`mixed_distance`；
4. `distance_per_completed`：总距离除以完成订单数；
5. `delivery_lateness`：每个实际送达节点的`max(0, arrival_time-late_i)`；同时报告总迟到、平均每完成订单迟到、迟到订单比例和最大迟到；
6. `accepted_response_time`：订单接受时刻减释放时刻；
7. `rejected_response_time`：订单拒绝时刻减释放时刻；
8. `trip_duration`：每个车次从实际`trip_start`到实际返场的时间；
9. `vehicle_active_time`：所有车次时长之和；若周转区间另有明确事件，则单独报告，不混入行驶服务时间；
10. `enroute_acceptances`：车辆已发车后被插入活动车次并最终完成的动态订单数；
11. `reassignments`：已接受未取订单改变具名车辆的次数；已取订单若出现改派则直接判为审计失败。

迟到采用到达时刻而非服务开始时刻，与现有后缀证书口径一致。乘客最大在途与取件硬窗继续由原审计器验证，本分析不重新定义可行性。

## 4. 一致性断言

实现必须逐行检查：

- 释放、接受、拒绝、取件、送达和返场事件可唯一配对；
- 由日志重建的完成量、客货完成量和车次数与保存行一致；
- 所有执行路段端点与车辆实际状态连续；
- 四种载荷距离之和与总距离误差不超过`1e-9`；
- 接受和拒绝答复均不早于释放，且不晚于相应答复截止；
- 已取订单始终由同一实体车送达；
- 640/640行全部纳入，任何解析失败均停止分析，不能删除失败行。

## 5. 统计输出

主层报告D0、D1、D2-MP的均值，并对D2-MP−D1计算32例配对均值差、10,000次实例级百分位自助95%区间和胜/平/负。距离、空驶、迟到和答复时间均属于次要描述性结局，不新增确认性显著性主张，也不作多重校正。

其余车队×答复层及MDW只给完整分层表。若完成量与距离的方向发生权衡，分别报告两个量，不构造未经运营数据标定的综合成本。

## 6. 停止规则与产物

若日志缺少足以唯一恢复某项指标的事件字段，该指标标为“不可由归档证据识别”，不得用推测补齐。允许为验证字段含义运行手算小例，但不得重跑正式方法替换归档结果。

计划产物：

- `analyze_dynamic_operational_metrics.py`：只读分析器；
- `dynamic_operational_metrics_v1.json`：逐层统计、配对差和断言；
- `dynamic_operational_metrics_result_20261110.md`：论文可用结果与限制；
- 独立复跑两次，JSON除生成时间外应字节一致，或使用确定性派生随机种子保证完整一致。

