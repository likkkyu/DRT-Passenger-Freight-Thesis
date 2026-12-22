# 随机行驶时间下的实时插单与承诺兑现：定向研究简报

**日期**：2026-11-11  
**模式**：Quick Research Brief  
**研究问题**：在保留已执行路段与实际下一操作、允许其后柔性插单的条件下，如何区分调度造成的承诺时移与随机交通造成的兑现误差，并检验有限承诺预算的可靠性？

> **AI Disclosure:** This brief was produced with AI-assisted research tools. The search, source verification, synthesis, and drafting were AI-assisted; final methodological choices remain the author's responsibility.

## 1. 执行摘要

现有文献支持把随机交通建成“执行环境”，而不是把论文主问题改写为静态随机车辆路径优化。动态DARP研究已经采用事件驱动仿真：实际行驶时间在车辆离开当前节点后揭示，随后只重排未执行部分；随机时间窗文献则常把可靠性写成逐顾客chance constraint，并把概率可行性检查嵌入原路径算法。对当前论文最稳妥的顺序是：第一步不改现有候选生成，在随机执行环境中先比较无预算D1与D2-MP，检验实时后缀重排增益是否仍存在；同时比较D2-MP的B=0、B=10和无约束端点，分解“计划时移”和“交通残差”；第二步仅在预设可靠性门被触发时，开发轻量的情景可行性过滤。这样既把在途插单保持为主问题，也能检验确定性B=10是否仍可兑现。

## 2. 检索与来源边界

- 检索日期：2026-11-11；
- 来源：出版社文章页、开放全文库、作者/大学机构库和DOI元数据；
- 关键词组合：`dynamic dial-a-ride`、`stochastic travel time`、`chance constraint`、`service level`、`real-time insertion`、`promise`、`digital twin`；
- 纳入：同行评审的动态DARP、随机时间窗路径、实时插入或服务可靠性原始研究；
- 排除：只处理随机需求而没有旅行时间/服务可靠性接口的研究、无正式出版元数据的二手总结；
- 本次为定向方法检索，不声称系统性回顾或穷尽覆盖。

共保留7项方法相关原始研究，核心证据来自EJOR、Transportation Research Part B和OR Spectrum。方法类型集中于计算优化/仿真，这是由研究问题决定的分布，不把它解释为文献缺陷。

## 3. 关键发现

### 3.1 随机执行与在线重排可以保持严格分层

Schilde、Doerner与Hartl在动态DARP中使用随时间和地点变化的随机速度；车辆离开节点时，仿真器揭示该段实际行驶时间，算法据此重新安排后续请求，而不是回写已经执行的路径（Schilde et al., 2014）<!--ref:schilde2014--><!--anchor:section:Dynamic%20variable%20neighborhood%20search-->。这一接口与本文“冻结实际下一操作、仅开放其后后缀”高度一致：随机性只改变锁定到达时刻和未来可行域，不授权中途改道。

Xiang、Chu与Chen更早把旅行时间波动、新请求、缺席、故障和拥堵作为动态事件处理，并用快速局部搜索在事件后重优化（Xiang et al., 2008）<!--ref:xiang2008--><!--anchor:section:Abstract-->。它证明动态随机DARP并不要求把所有随机因素一次性塞进一个先验静态模型。

**证据强度**：中等偏强。两项均为同行评审的计算研究；Schilde等提供开放全文和明确事件接口，但两者的应用均为载客DARP，不能直接证明客货共运下的数值效果。

### 3.2 服务可靠性应与路由目标分开

Ehmke、Campbell与Urban对随机行驶时间VRPTW施加逐顾客chance constraint：控制违反各自时间窗的概率，同时保留传统路由成本目标；其概率可行性检查被设计成可嵌入其他VRPTW算法的模块（Ehmke et al., 2015）<!--ref:ehmke2015--><!--anchor:section:Abstract-->。这支持本文把概率兑现检查放在D2-MP候选证书之后，而不替换其插入邻域和排序逻辑。

Fu在随机、时变拥堵的DARP中递推近似各站到达时刻分布，并指出随机交通会使原本满足预约时刻的计划发生迟到（Fu, 2002）<!--ref:fu2002--><!--anchor:section:Abstract-->。因此只报告最终时间窗迟到仍不足以衡量首次公布时刻的可靠性，必须继续保留本文已经建立的首次承诺账本。

**证据强度**：中等。两项是同行评审方法论文，但以先验路径或预约服务为主；将其嵌入事件驱动D2-MP属于本文的方法迁移，需要独立实验验证。

### 3.3 随机性不能只用独立同分布弧噪声代表

Schilde等使用时段平均速度和事故信息，显式保留时间、空间相关性；其开放全文说明数据来自维也纳浮动车与事故记录（Schilde et al., 2014）<!--ref:schilde2014--><!--anchor:section:Travel%20time%20calculation-->。较新的相关随机VRPTW研究也把相关性和时间依赖同时视为概率可行性检查的核心难点，而不是可忽略细节（Bomboi et al., 2022）<!--ref:bomboi2022--><!--anchor:section:Introduction-->。

在当前没有真实路网数据的阶段，实验可以用“时段共同冲击+弧级独立冲击”的透明合成模型保留相关性，但只能称压力测试，不能称交通校准。

**证据强度**：中等。相关性的重要性有方法论文支持；具体参数仍需真实数据或明确的合成敏感性设计。

### 3.4 高动态环境要求事件响应与后台计算分工

Ritzinger等用数字孪生同步车辆动作、实际服务/行驶时间与计划，并发现高随机环境下应更频繁地在事件发生时重排，同时保留后台优化以满足短响应时间（Ritzinger et al., 2022）<!--ref:ritzinger2022--><!--anchor:section:Abstract-->。Schulz与Pfeiffer则在客户请求间隙中进行预计算，并用并行、聚类和抽样控制实时响应开销（Schulz & Pfeiffer, 2026）<!--ref:schulz2026--><!--anchor:section:Introduction-->。

这与现有D2-MP的多计划池和后台刷新结构相容。随机扩展不应在每次新订单出现时求解大型随机规划；优先方案是保留确定性快速枚举，在候选证书之后增加有上限的可靠性检查。

**证据强度**：中等偏强。两项均来自同行评审动态DARP计算研究，并直接讨论事件响应和后台计算；但其目标与本文硬4客货约束不同。

## 4. 对论文模型的建议

将公开承诺上界定义为

\[
L_i^P=\widehat P_i^0+B,\qquad L_i^D=\widehat D_i^0+B,
\]

其中\(B\)仍是对顾客公开的最大计划时移，不包含数值容差。随机扩展在事件\(e\)的信息集\(\mathcal F_e\)下检验

\[
\Pr(\widetilde P_i\le L_i^P\mid\mathcal F_e)\ge 1-\alpha,
\qquad
\Pr(\widetilde D_i\le L_i^D\mid\mathcal F_e)\ge 1-\alpha.
\]

已取订单继续只保护送达。实际偏移应拆成

\[
\widetilde T_i-\widehat T_i^0=
(\widehat T_i^{\mathrm{last}}-\widehat T_i^0)
+(\widetilde T_i-\widehat T_i^{\mathrm{last}}),
\]

前项是在线重排造成的计划时移，后项是从最后一次可用预测到实际服务的交通残差。只有这样的分解才能判断违约究竟来自插单策略还是交通噪声。

## 5. 推荐研究顺序

1. **随机执行压力测试**：不改变既有候选与排序，先在共同噪声下比较无预算D1与D2-MP，再比较D2-MP的B=0、B=10、无约束端点；
2. **预设触发门**：若B=10的送达超预算服务比例超过5%，或超额分钟P95超过2分钟，再开发风险感知过滤；
3. **轻量风险层**：只对确定性排序靠前的候选做有限情景检查，保持冻结边界和秒级响应；
4. **独立验证**：风险情景与实际执行噪声使用不同随机流，并在新实例上报告完成量、活动插单、承诺兑现和计算尾部；
5. **真实校准留作后续**：取得路网轨迹后再估计时段、空间相关性与尾部分布，不用当前合成参数冒充真实交通。

## 6. 局限

- 本次不是系统性回顾，未做正式双人筛选；
- 部分来源只能核对摘要和出版元数据，因此不对其完整方法弱点作全文级判断；
- chance constraint文献多为静态或预约型VRPTW/DARP，迁移到硬4客货共运在线插单需要本项目自己的语义见证和外部实验；
- 合成随机交通只能用于机制压力测试，不能给出实际城市服务可靠性。

## 7. 参考文献

Bomboi, F., Buchheim, C., & Pruente, J. (2022). On the stochastic vehicle routing problem with time windows, correlated travel times, and time dependency. *4OR, 20*(2), 217–239. https://doi.org/10.1007/s10288-021-00476-z

Ehmke, J. F., Campbell, A. M., & Urban, T. L. (2015). Ensuring service levels in routing problems with time windows and stochastic travel times. *European Journal of Operational Research, 240*(2), 539–550. https://doi.org/10.1016/j.ejor.2014.06.045

Fu, L. (2002). Scheduling dial-a-ride paratransit under time-varying, stochastic congestion. *Transportation Research Part B: Methodological, 36*(6), 485–506. https://doi.org/10.1016/S0191-2615(01)00014-5

Ritzinger, U., Puchinger, J., Rudloff, C., & Hartl, R. F. (2022). Comparison of anticipatory algorithms for a dial-a-ride problem. *European Journal of Operational Research, 301*(2), 591–608. https://doi.org/10.1016/j.ejor.2021.10.060

Schilde, M., Doerner, K. F., & Hartl, R. F. (2014). Integrating stochastic time-dependent travel speed in solution methods for the dynamic dial-a-ride problem. *European Journal of Operational Research, 238*(1), 18–30. https://doi.org/10.1016/j.ejor.2014.03.005

Schulz, A., & Pfeiffer, C. (2026). Efficient insertion and reoptimization algorithms for a customer-oriented dynamic dial-a-ride problem. *OR Spectrum, 48*, 541–586. https://doi.org/10.1007/s00291-026-00847-0

Xiang, Z., Chu, C., & Chen, H. (2008). The study of a dynamic dial-a-ride problem under time-dependent and stochastic environments. *European Journal of Operational Research, 185*(2), 534–551. https://doi.org/10.1016/j.ejor.2007.01.007
