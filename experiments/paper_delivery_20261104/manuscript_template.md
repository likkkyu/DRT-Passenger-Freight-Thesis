# 选择性客货运输的拒单感知注意力调度

作者：　　　　　　　　　

单位：　　　　　　　　　

摘要：面向运输资源受限条件下的客货协同服务，研究订单预先已知、具有独立客货容量、取送配对及乘客乘车时间约束的选择性路径问题。将拒单动作与节点访问纳入同一注意力解码策略，利用动态约束掩码和在途订单完成检查组织路线，并独立核验完成服务、主动拒单与终止残留。采用三个独立训练种子进行学习拒单与服务优先规则的配对比较，在共同测试实例上与模拟退火、遗传算法比较，并考察需求组成和时间约束变化。{{ABSTRACT_RESULTS}}研究将订单选择、路线构造与可行性核验衔接，为需求响应客货服务的调度与参数配置提供可复核的实验依据。

关键词：需求响应交通；客货协同；选择性取送；拒单决策；注意力机制

## Attention Based Scheduling with Explicit Rejection for Selective Passenger and Freight Transport

Author and affiliation:　　　　　　　　　

Abstract: This study addresses static selective pickup and delivery with separate passenger and cargo capacities, paired service and passenger ride time limits. An attention policy integrates a rejection action with node visits, supported by dynamic feasibility masks and open order completion checks. Completed, explicitly rejected and residual orders are independently audited. Three independently trained seeds compare learned rejection timing with a service priority rule. Simulated annealing and a genetic algorithm are evaluated on common instances, while scenario tests examine demand composition and time constraints. {{ENGLISH_RESULTS}} The study provides a reproducible link between order selection, route construction and feasibility evaluation for demand responsive passenger and freight services.

Key words: demand responsive transport; passenger and freight integration; selective pickup and delivery; rejection timing; attention mechanism

## 0 引言

客货需求共享车辆能够将出行服务与小件配送纳入同一调度过程。农村客货邮融合政策提出在保障乘车需求和运输安全的条件下统筹运输资源[1]；实际应用还需满足车辆适配和货物隔离要求。综合客货运输研究覆盖不同网络与组织层级[2]，Share-a-Ride问题则将乘客与包裹的取送安排共同纳入车辆路径[3]。现有研究进一步考察网约客运与物流车辆混合配置[4]，以及农村公交和快递车辆的协作路径规划[5]。本文聚焦可重组路线的静态需求响应服务，以合成需求评估既定车队下的订单选择与取送组织。

注意力模型可通过逐节点构造学习路径启发式[6]，配对取送学习研究进一步利用订单关联结构表示节点依赖[7]。已有研究也将拒单引入多车辆时间窗问题，以协调路线长度和未服务需求[8]。客货配对取送还需同时处理两类容量、乘客在途时长和已取未送订单，拒单不能替代对已开始订单的履约。由此，需要在同一执行语义下衔接订单选择、路线构造与独立约束核验。

本文构建拒单感知注意力调度框架：策略学习拒单时机，按确定规则选择被拒订单；动态掩码与完成检查维护运行条件；评价同时记录服务构成和分项成本。实验围绕统一约束下的路线质量、拒单机制的训练随机性以及需求和时间约束的场景响应展开。

## 1 问题描述与评价模型

### 1.1 服务场景与运行约束

订单集R包含乘客和货物两类请求，每单i对应取件节点p_i、送达节点d_i、需求及时间窗。车辆从同一车场出发并返回，客舱与货舱容量独立。将每次出场视为一次派遣，派遣数K不超过⌈N/6⌉；不引入同一物理车辆即时多趟复用。订单去向分为完成服务、显式拒绝、终止未完成，数量分别记为n_s、n_r、n_u。

$$n_s+n_r+n_u=N. \qquad (1)$$

被接受订单由同一车次先取后送。各路段两类载荷均不超过对应容量；取件满足时间窗，营业时段内完成返回，单趟持续时间不超过3 h。乘客在途时间从取件服务结束计至送达服务开始，总时长不超过70 min，超过直达时间的部分不超过30 min。最多同时携带6个已取未送订单。每趟4单是派遣构造目标，其不足情况单独统计，不作为独立物理可行性判据。正式有效解要求n_u=0且全部物理运行约束通过。

### 1.2 优化目标与成本解释

训练及统一搜索采用归一化加权目标J，报告成本C保留原始模型费用：

$$J=Ẽ+2.5(D̃_p+D̃_c)+3Ṽ+575n_r+750n_u+200T; \qquad (2)$$

$$C=E+D_p+D_c+20K+575n_r+750n_u+200T. \qquad (3)$$

E为载重相关能耗费用，D_p和D_c为两类送达迟到费用，Ṽ为车辆费用的归一化值，T为累计单趟超时小时数。乘客迟到按0.6单位/min计费；货物迟到先按实例累计，再对0～30、30～60和超过60 min的部分分别按0.06、0.18、0.36单位/min计费。归一化常数固定为对应训练模型保存的配置。拒单和未完成项表达服务损失，因此C是含惩罚的综合成本，不能直接解释为实际运营支出或利润。

## 2 拒单感知注意力调度

### 2.1 配对表示与联合动作

节点输入包括二维位置、两类容量归一化需求和时间窗上下界，共6维，叠加车场、乘客取送、货物取送五类角色嵌入。六层多头注意力编码器提取节点关系，并对同一订单的取送节点加入可学习配对偏置。解码上下文拼接当前位置嵌入、剩余两类容量、归一化时间和剩余派遣预算，分别计算节点访问和拒单动作得分；订单状态通过动态掩码约束访问。

![图1 拒单感知注意力调度框架](figures/fig1_framework.png)

拒单仅针对尚未开始服务的订单。策略选择拒单动作时，按最早取件截止时间确定具体被拒订单；因此学习对象是拒单时机，而非任意订单编号。节点访问与拒单共同通过掩码后的概率分布参与训练，测试使用贪心选择。该设计将资源不足时的主动选择与终止残留区分开来。

### 2.2 运行检查与策略优化

动态掩码筛除违反访问状态、取送先序、容量及时间条件的动作，并前瞻检查乘客送达与返场。推理时禁止在仍有已取未送订单的状态下拒单或返回车场；若常规动作全部不可用，检查最多6个在途订单的送达排列，找不到可完成序列则记录失败，不将其清理成成功。独立标量回放不调用环境掩码，逐路段核验容量、时窗、乘车时间、返场、车队和订单去向，时间容差为10⁻⁴ h。所有比较方法采用相同规则。

每个实例采样一条构造轨迹，以批内平均目标作为停止梯度的基线，最小化：

$$L=B⁻¹∑ᵢ[J_i-stopgrad(J̄)]ℓ_i, \qquad (4)$$

其中B为批大小，J̄为批内平均目标，τ_i为轨迹，π_θ为参数θ的策略，ℓ_i=log π_θ(τ_i)为轨迹对数概率。采用AdamW和余弦学习率调度；嵌入及隐藏维度256、注意力头8、批大小16、初始学习率5×10⁻⁵、权重衰减10⁻⁵。每个独立训练运行20轮，每轮2048例，验证集500例；检查点按验证集无残留、服务率较高、目标较低依次优先选择，测试结果不参与选择，最终物理可行性由独立回放核验。

## 3 实验与结果

### 3.1 实例、对照与统计单位

实验采用10 km×10 km欧氏区域内的50单合成实例。乘客请求生成概率记为ρ，基准ρ=0.6；乘客需求80%为1～2人，其余为3～4人，货物需求为1～3单位。客舱15人、货舱20单位，速度25 km/h，节点作业3 min，营业时段10:00—16:00，取件窗口基准1 h。结果分为共同500例基准重评、开发集选参及冻结后的独立共同测试，数据用途分别记录。

学习拒单与服务优先规则各使用1234、4321、8765三个独立训练种子。规则组在存在可服务真实节点时屏蔽拒单，否则在环境允许时拒单；其余网络、训练预算、物理规则和检查点选择规则相同。按训练种子配对报告结果，不将500个实例当作500次训练重复[9]。

传统基线为模拟退火（SA）和遗传算法（GA）。二者按订单排列提出候选，共用动态约束回放；计划动作被掩码禁止时按固定后备规则执行，因此最终路线允许节点级交叉取送。SA的2-opt保持原订单集合，GA采用序列交叉和交换变异。{{BASELINE_PROTOCOL}}开发样本和选参轨迹不计入最终测试。全部分数、动作、归一化配置和独立审计随实验归档。

### 3.2 共同测试下的服务与路线质量

{{MAIN_RESULTS_TEXT}}

{{MAIN_RESULTS_TABLE}}

![图2 共同测试中的服务覆盖和综合成本](figures/fig2_comparison.png)

{{MAIN_BOUNDARY_TEXT}}

### 3.3 拒单时机对照

{{ABLATION_TEXT}}

{{ABLATION_TABLE}}

学习拒单与服务优先规则都允许主动拒绝订单，该对照衡量可学习时机相对于确定规则的增量，而非“允许拒单”相对于“全部订单必须服务”的差异。结合跨训练种子的方向变化解释机制表现，不以单个最好种子代替平均结果。

### 3.4 场景敏感性与运输解释

固定训练种子1234的学习策略，对需求组成、乘客取件窗口和额外乘车上限设置17个场景，每场景500例。取件窗口只调整乘客取件截止时间，固定起点和送达窗口，截止时间受营业结束裁剪；窗口及乘车上限对照使用相同底层订单。需求比例场景重新生成订单分布，不能视为完全相同订单的参数配对。

乘客取件窗口从0.5倍增至1.5倍时，服务率由88.668%增至92.780%，增加4.112个百分点。在乘客请求比例0.9时，窗口由0.75倍增至1.25倍对应4.568个百分点的提升，而比例0.3时对应0.332个百分点。分类型看，两种比例下乘客服务率分别增加4.704和3.008个百分点，货物服务率分别变化+3.361和−0.825个百分点。总服务变化同时体现受窗口调整影响的订单数量与客货路径耦合，需结合分类指标解释。

![图3 固定策略的场景敏感性](figures/fig3_sensitivity.png)

额外乘车上限由15 min增至45 min时，服务率由92.168%变为91.644%，未表现出单调收益。约束放宽会改变固定贪心策略的动作，不能据此推断真实最优解随约束放宽而变差。基准场景综合成本中拒单项约占90.02%，解释运输效果时应同时考察客货分类服务、能耗和延误，不能以综合目标下降代替节能结论。

17个场景共8500次评价均通过既定容差下的物理约束审计，无残留。该组结果作为开发阶段的单策略探索性证据，不用于跨训练种子稳定性或全局参数最优性的推断。

{{SENSITIVITY_CONFIRMATION}}

## 4 结论

本文将拒单时机与节点访问联合建模，通过动态运行检查和独立路线回放连接订单选择、取送构造与服务评价。{{CONCLUSION_RESULTS}}场景分析表明，乘客取件窗口柔性对高乘客比例需求更为敏感，额外乘车上限的放宽则不必然改善固定策略表现。研究为有限资源下需求响应客货服务的参数配置提供计算实验依据，实际线路应用仍需结合路网行程时间、需求与车辆适配进行校准。

## 参考文献

[1] 交通运输部等. 关于加快推进农村客货邮融合发展的指导意见：交运发〔2023〕179号[Z]. 2023.

[2] DERSE O, VAN WOENSEL T. Integrated People and Freight Transportation: A Literature Review[J]. Future Transportation, 2024, 4(4): 1142–1160. DOI:10.3390/futuretransp4040055.

[3] LI B, KRUSHINSKY D, REIJERS H A, et al. The Share-a-Ride Problem: People and parcels sharing taxis[J]. European Journal of Operational Research, 2014, 238(1): 31–40. DOI:10.1016/j.ejor.2014.03.003.

[4] JI W, LIU S, HAN K, et al. The Share-a-Ride Problem with mixed ride-hailing and logistic vehicles[J]. Transportation Research Part E: Logistics and Transportation Review, 2024, 192: 103758. DOI:10.1016/j.tre.2024.103758.

[5] ZHOU X, ZHAO C, XIE F. Collaborative Delivery Route Planning for Rural Public Buses and Express Delivery Vehicles Based on Passenger and Freight Integration[J]. Transportation Research Record, 2025, 2679(6): 381–408. DOI:10.1177/03611981251318333.

[6] KOOL W, VAN HOOF H, WELLING M. Attention, Learn to Solve Routing Problems![C/OL]//ICLR. 2019. https://openreview.net/forum?id=ByxBFsRqYm.

[7] ZONG Z, ZHENG M, LI Y, et al. MAPDP: Cooperative Multi-Agent Reinforcement Learning to Solve Pickup and Delivery Problems[C]//Proceedings of the AAAI Conference on Artificial Intelligence. 2022, 36(9): 9980–9988. DOI:10.1609/aaai.v36i9.21236.

[8] ZHANG R, ZHANG C, CAO Z, et al. Learning to Solve Multiple-TSP With Time Window and Rejections via Deep Reinforcement Learning[J]. IEEE Transactions on Intelligent Transportation Systems, 2023, 24(1): 1325–1336. DOI:10.1109/TITS.2022.3207011.

[9] HENDERSON P, ISLAM R, BACHMAN P, et al. Deep Reinforcement Learning That Matters[C]//Proceedings of the AAAI Conference on Artificial Intelligence. 2018, 32(1): 3207–3214. DOI:10.1609/aaai.v32i1.11694.

基金项目：　　　　　　　　　

通讯作者：　　　　　　　　　
