# 一辆车未决层的单趟8单补证协议

## Material Passport

- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: plan
- Origin Date: 2026-11-10
- Verification Status: FROZEN AFTER VALIDATION STATUS REVIEW, BEFORE SCIP RUN
- Version Label: dynamic_perfect_information_cap1_resolution_v1
- Scope: post-hoc positive-witness completion; not preregistered validation recovery
- Execution: serial CPU SCIP; no GPU

## 固定目标

`dynamic_perfect_information_validation_v1`中两辆车16/16层均取得8单证书；一辆车只有8/16层取得可串接4+4证书。固定未决实例为：`0,5,7,8,9,10,14,15`。不得根据本补证结果增删实例。

4+4未找到只排除了“两趟各4单”的满覆盖形态。一辆车仍可能用单趟完成8单。V2协议已预先声明可另寻这种正向见证。

## 补证方法

对上述8个实例：

1. 使用与验证相同的释放时刻，把每个取件最早服务提升至`max(原最早, 释放)`；
2. 运行`BoundarySafeSCIP`，车辆/路线槽数固定为1，单线程、求解器种子1234，每例10秒；
3. 只把`completed=8`且原始实例物理审计通过的路线作为正向见证；
4. 用`trip_spec`和`minimum_fleet`重新构造单趟时间表，再用`audit_joint`独立核验释放、容量、时间窗、乘客在途、闭场、返场和硬4；
5. 一旦完成8单，因为8是订单总数，即可记`optimal_ceiling_certified`，不要求SCIP成本目标或原生gap收敛；
6. 若未找到8单，保持`unresolved`。`timelimit`、较低可行解或双界均不得解释为完成量小于8的证明。

## 报告边界

补证是看过验证未决状态后的后验完整性工作。即使8层全部补齐，也不能把原协议的`full_32_layer_analysis_authorized=false`改写为预注册成功；只能另报“24层原4+4证书 + 若干层后验单趟正向证书”。统计分析必须明确证书来源。

若8层全部补齐，可对32层作带后验标签的描述性汇总；不执行原预注册的自助区间。若仍有未决层，只报告已证实层和原始在线完成量。
