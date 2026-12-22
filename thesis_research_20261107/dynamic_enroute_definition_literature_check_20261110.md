## Material Passport

- Workflow: academic-research-suite / fact-check
- Question: whether “freeze the actual next operation and reoptimize only future locations” is a literature-supported dynamic-routing execution boundary
- Search Date: 2026-11-10
- Scope: targeted verification of primary papers and an established review; not a systematic review
- Verification Status: VERIFIED for the four claims below

# “在途插单”与下一操作承诺的文献事实核查

## 总体判断

本文采用的执行语义有直接文献依据：动态车辆路径并不要求车辆在每次新请求到达时改变当前目的地；一种常见且更易实施的边界是固定已经执行的决定和已经通知/正在驶向的下一客户，仅更新其后的未来访问。本文应把这一机制称为“冻结实际下一操作后的活动车次插单”或“承诺安全的柔性后缀重规划”。“行驶中改道（en-route diversion）”是更强的操作，会改变车辆当前正在驶向的目标，不应与本文方法混称。

## 逐项核查

1. **动态问题的基本定义——已验证。** Psaraftis、Wen和Kontovas将动态VRP概括为：问题输入在路线确定过程中并发到达和更新；若预先生成路线且执行中不再依据实时信息优化，则属于静态问题。这支持本文用请求释放、即时接受/拒绝和执行中路线更新界定动态性，而不要求当前弧必须可改。[Psaraftis et al. (2016)](https://doi.org/10.1002/net.21628)

2. **下一客户承诺——已验证。** Soeffker、Ulmer和Mattfeld假设接受、拒绝及车辆分配一经做出即固定；车辆开始服务一个客户时，路线中的下一客户已经收到通知，因此新请求不能插在该客户之前。这与本文“实际下一操作冻结、新订单只能进入其后”的约束高度一致，但其问题是单节点服务而非客货成对取送。[Soeffker et al. (2024)](https://doi.org/10.1007/s00291-024-00747-1)

3. **车辆位于弧上时的状态与多计划兼容——已验证。** Ackermann和Rieck明确允许决策时车辆正在弧上，此时状态记录下一客户及到达时刻，且该下一位置固定并必须首先服务；新方案只能改变未来位置。他们的multiple plan approach还要求备选计划持续与实际执行的distinguished plan兼容。这直接支持本文的“已执行前缀+冻结下一操作+柔性后缀”和多计划池设计。[Ackermann & Rieck (2025)](https://doi.org/10.1007/s00291-025-00809-y)

4. **行驶中改道是更强且有实施代价的控制——已验证。** Ferrucci和Bock把改变车辆当前目标的en-route diversion单独建模，并用惩罚控制改道数量，因为重新规划当前行程会增加驾驶员响应与操作负担。这支持本文把“不改变正在执行的弧”定位为有意的执行承诺，而不是算法缺陷。[Ferrucci & Bock (2015)](https://doi.org/10.1016/j.trb.2015.03.003)

## 来源质量矩阵

| 来源 | 类型/层级 | 期刊与版本 | 对本文主张的直接性 | COI/风险 | 综合判断 |
| --- | --- | --- | --- | --- | --- |
| Psaraftis et al. 2016 | 领域综述，Level V | *Networks*，DOI已核对 | 支持动态/静态定义 | 未发现与定义相关的商业利益；非系统综述 | Grade A，定义性背景 |
| Soeffker et al. 2024 | 单项方法与计算研究，Level VI | *OR Spectrum*开放正式版本 | 直接给出下一客户通知与不可前插假设 | 场景假设依赖应用 | Grade A，直接机制证据 |
| Ackermann & Rieck 2025 | 单项方法与计算研究，Level VI | *OR Spectrum*正式版本 | 直接给出弧上状态、固定下一位置和未来路线更新 | 多计划池规模和算法不同于本文 | Grade A，最直接的方法锚点 |
| Ferrucci & Bock 2015 | 单项方法与计算研究，Level VI | *Transportation Research Part B*，DOI已核对 | 直接界定当前目标改道及其代价 | 以驾驶员负担为应用解释 | Grade A，边界/反例机制 |

## 论文可用定位

建议正文不要声称“本文首次提出冻结下一站”。更准确的贡献是：把文献已有的下一操作承诺边界扩展到客货成对取送、逐趟硬4、已取原车送达、有限实体车返场周转和有界多计划后缀重排的联合环境，并用事件日志直接度量活动车次及物理行驶阶段的插单。

## 核查局限

- 这是围绕一个明确执行语义的定向事实核查，不证明已穷尽所有动态VRP执行边界。
- 四篇文献的对象分别包含普通服务、DARP和紧急货运；它们支持冻结边界的合理性，不直接证明本文客货共运算法的效果。
- Ferrucci和Bock的出版页正文访问受限，题录和核心机制由出版社索引摘要及TRID DOI元数据交叉核对；未据此引用超出摘要范围的数值结论。
