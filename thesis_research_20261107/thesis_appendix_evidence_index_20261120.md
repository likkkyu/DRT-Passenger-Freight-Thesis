# 学位论文附录证据与复现索引

## 1. 编制目的

本索引把项目中的协议、原始轨迹、分析结果、独立验证和图件源数据按论文主张重新组织。附录不按开发日期罗列全部试验，而围绕正文中需要复核的模型语义、主效应、机制、边界和复现材料展开。

## 附录A 模型语义与可行性见证

本附录索引覆盖以下内容：

1. 冻结操作、非零初始载荷、在载订单、硬4、返场和周转的手工案例；
2. 47,178个途中截断状态的静态—动态后缀一致性复核；
3. 订单释放、接受、取送、车辆绑定和终态账本的独立事件审计规则；
4. 数值容差\(\varepsilon=0.006\)分钟的用途及其与业务承诺预算的区别。

主要档案：

- `dynamic_suffix_cases_v1.json`；
- `dynamic_suffix_replay_v1.json`；
- `dynamic_suffix.py`；
- `check_dynamic_suffix_cases.py`；
- `check_dynamic_suffix_replay.py`；
- `audit_dynamic_events.py`；
- `verify_dynamic_pilot.py`。

正文对应：第3章模型可行性、第4章`SuffixReplay`和第5章语义验证。

## 附录B 确定性主实验完整结果

本附录索引覆盖以下内容：

1. 32个N50共同实例的生成规则和指纹去重；
2. 5/6辆车、15/45分钟答复窗口下D0-E、D1-SP-E、D2-MP-E及等待策略的完整分层表；
3. 实例级完成量、动态完成、活动插单、车次、距离和墙钟时间；
4. 10,000次配对百分位自助抽样设置及主种子20261109；
5. 640条正式轨迹的审计摘要。

主要档案：

- `dynamic_factorial_confirmation_protocol_20261109.md`；
- `dynamic_factorial_confirmation_analysis_v1.json`；
- `dynamic_factorial_confirmation_validation_20261109.md`；
- `dynamic_factorial_confirmation_d0_earliest_v2/`；
- `dynamic_factorial_confirmation_d1_earliest_v2/`；
- `dynamic_factorial_confirmation_d2_earliest_v2/`；
- `figures_dynamic_thesis_v1/figure_dynamic_effects_source.csv`。

正文对应：第5.2节及第5.5节。

## 附录C 活动车次与运营机制重建

本附录索引覆盖以下内容：

1. 动态订单进入场站成团或活动车次的分类规则；
2. 行驶、站前等待和服务三个冻结物理子阶段的判定；
3. 空驶、仅载客、仅载货和客货混载距离的逐路段重建；
4. 总距离、单位完成距离、车次、迟到和答复时间的完整配对区间；
5. `hold_50`与可行即受理的接单时机消融。

主要档案：

- `dynamic_insertion_metrics_protocol_20261110.md`；
- `dynamic_insertion_metrics_result_20261110.md`；
- `dynamic_insertion_metrics_v1.json`；
- `dynamic_physical_subphase_protocol_20261110.md`；
- `dynamic_physical_subphase_result_20261110.md`；
- `dynamic_physical_subphase_validation_v1.json`；
- `dynamic_operational_metrics_protocol_20261110.md`；
- `dynamic_operational_metrics_result_20261110.md`；
- `dynamic_operational_metrics_v1.json`；
- `dynamic_immediate_response_result_20261111.md`；
- `figures_dynamic_insertion_v1/`；
- `figures_dynamic_thesis_v1/figure_load_composition_source.csv`。

正文对应：第5.5、第5.7和第5.11节。

## 附录D D2组件消融与稳健性

本附录索引覆盖以下内容：

1. D1-SP、D2-SP、D2-MP2和D2-MP4的16例共同实例结果；
2. D2-SP−D1-SP和MP4−D2-SP的实例级差值；
3. 计划池实际使用次数、决策时间及池规模不单调现象；
4. 动态比例、提前量、车队规模和答复窗口的12层描述性结果；
5. 点态区间与未作多重校正的说明。

主要档案：

- `dynamic_d2_component_ablation_protocol_20261112.md`；
- `dynamic_d2_component_ablation_result_20261112.md`；
- `dynamic_d2_component_ablation_analysis_v1.json`；
- `dynamic_d2_component_ablation_verification_v1.json`；
- `verify_dynamic_d2_component_ablation.py`；
- `dynamic_robustness_protocol_20261109.md`；
- `dynamic_robustness_analysis_v1.json`；
- `dynamic_robustness_validation_20261110.md`。

组件独立验证哈希：`fe14e78971a3daf235787f760cbab53108c4ab0984fcd159deb15e3a8c3d700f`。

正文对应：第5.6节和第5.11.1节。

## 附录E 首次服务承诺预算

本附录索引覆盖以下内容：

1. 首次取件/送达计划记录和正向时移定义；
2. \(B=0,5,10,15,20,25,30,\infty\)分钟的外部16例结果；
3. 确定性执行中的超预算审计；
4. 服务量、活动插单、空驶、单位完成距离和最终迟到前沿；
5. 为什么\(B=10\)是当前预设门下的最小经验可行预算而非最优预算。

主要档案：

- `dynamic_commitment_budget_external_protocol_20261111.md`；
- `dynamic_commitment_budget_external_result_20261111.md`；
- `dynamic_commitment_budget_external_analysis_v1.json`；
- `dynamic_commitment_budget_external_validation_v1.json`；
- `verify_dynamic_commitment_budget_external.py`；
- `figures_dynamic_commitment_budget_v1/`。

主分析哈希：`6e1ecdfbc0cf066ec523dc18d563de59129385a9b735100bf5e120cd941af8ab`；独立验证哈希：`cb10b1abf156c1104978e8a9334a26ad473532a2a10f8b33580e98701f502406`。

正文对应：第5.8节和第6.2.3节。

## 附录F 随机交通执行压力测试

本附录索引覆盖以下内容：

1. 路段开始时揭示实际行驶时间、冻结实际目的节点的状态转移；
2. 中、高压力参数及30分钟共同区块相关结构；
3. 16个独立实例、每等级30个实例内交通复制的层级设计；
4. 两级自助抽样过程和种子20261113；
5. 活动车次、行驶中插单、动态完成、距离效率和迟到风险；
6. 计划时移与交通兑现残差的分解；
7. B10在随机交通中的实际超预算风险。

主要档案：

- `dynamic_stochastic_confirmation_protocol_20261112.md`；
- `dynamic_stochastic_confirmation_result_20261112.md`；
- `dynamic_stochastic_confirmation_analysis_v1.json`；
- `dynamic_stochastic_confirmation_verification_v1.json`；
- `verify_dynamic_stochastic_confirmation.py`；
- `analyze_dynamic_service_recheck.py`复算第5.7.3节订单配对、第5.10节闭场前完成量及返场超限分解；

图5-5由 `plot_stochastic_epoch_scenes.py` 从同一正式归档生成。第5.10.3节的客货分解、共同乘客在途时间与超时幅度可通过运行 `python analyze_dynamic_epoch_service_mix.py dynamic_stochastic_epoch_formal_20261128` 从正式归档复算，结果对照文件为 `dynamic_epoch_service_mix_20261128.json`。

- `dynamic_stochastic_confirmation_d1_m_v1/`、`dynamic_stochastic_confirmation_d1_h_v1/`；
- `dynamic_stochastic_confirmation_d2_m_v1/`、`dynamic_stochastic_confirmation_d2_h_v1/`；
- `dynamic_stochastic_confirmation_b10_m_v1/`、`dynamic_stochastic_confirmation_b10_h_v1/`。

主分析哈希：`c6bc7230d762aba9db445abd1c09be8e08523350195ac502db7887df71eaaaeb`；独立验证哈希：`c306b81b9c90de82935356590461732e1e72587bfa9feeb5e6a7b567306f5a3f`。

正文对应：第5.10节和第6章6.1、6.5节。

## 附录G 搜索边界与信息参照

本附录索引覆盖以下内容：

1. 节点上限8的局部完整重排枚举规则；
2. 5,997个投影、71个折叠后可行状态及D1/D2覆盖；
3. 需要移动已取订单送达位置的3个遗漏状态；
4. N8、2辆车、16例的离线完美信息枚举；
5. 在线D0/D1/D2与8单满覆盖证书的复合差距；
6. 为什么该差距不能称为EVPI或单一算法误差。

主要档案：

- `dynamic_local_exact_coverage_validation_20261110.md`；
- `dynamic_local_exact_coverage_v1/`；
- `verify_dynamic_local_exact_coverage.py`；
- `dynamic_perfect_information_validation_protocol_20261110.md`；
- `dynamic_perfect_information_validation_result_20261110.md`；
- `dynamic_perfect_information_validation_v1/`；
- `verify_dynamic_perfect_information_validation.py`。

正文对应：第5.11.2至5.11.3节和第6章6.2.1、6.5节。

## 附录H 复现环境与文件完整性

本附录索引记录以下复现信息：

1. Python版本、核心依赖及操作系统；
2. 正式运行目录中的`protocol.json`、`cases.json`、`rows.jsonl`、`summary.json`和源码快照；
3. 随机种子、共同随机数和实例指纹去重规则；
4. 分析脚本、独立验证脚本及输出哈希；
5. 图件源CSV、矢量图、位图和替代文本；
6. 失败或被替代目录保留但不进入正式结果的规则。

图件生成遵循可追溯、诚实编码、色彩冗余、矢量与高分辨率位图并存的程序化制图规范，[Kassis et al. (2026)](https://doi.org/10.48550/arXiv.2609.00065)。其中，图4-1的生成脚本、PDF、SVG、600 dpi不透明RGB位图、替代文本和来源清单统一保存在`figures_dynamic_algorithm_v1/`；该来源只说明科研智能体辅助制图的程序规范，不构成本文动态调度算法的理论依据。

本论文主实验订单实例、请求释放、交通扰动与事件轨迹均由合成生成器和离散事件模拟器产生；补充场景利用公开出租车GPS技术示例的匿名粗粒度代理统计，生成的订单不包含原始个体乘客记录、车辆标识或原始轨迹。支撑正文结论的正式实例、逐事件轨迹、分析结果、图表源数据、源码快照和独立验证文件均已在项目证据档案中保存。当前尚未分配公共仓库永久标识符，因此本稿不把本地路径或移动Git分支表述为公开获取渠道；最终公开版须以真实仓库名称、固定版本和DOI/登录号替换该状态说明，并增加正式数据集引用。

数据与代码可用性草案、核心证据分类、仓库计划和待确认字段见`thesis_data_code_availability_20261121.md`。2026-11-21复核环境另存为`thesis_revalidation_environment_20261121.yml`，只说明当前复核条件，不追认为原始正式运行环境。正文可用性声明应保持简洁，完整文件清单和哈希由仓库manifest及本附录承担。

统计报告审计与统一入口：

- `thesis_chapter_5_statistics_audit_20261121.md`；
- `verify_thesis_statistics_contract.py`；
- `thesis_narrative_audit_20261121.md`；
- `verify_thesis_narrative_contract.py`；
- `thesis_data_code_availability_20261121.md`；
- `verify_thesis_availability_contract.py`；
- `thesis_revalidation_environment_20261121.yml`；
- `verify_thesis_manuscript.sh`。

原始正式运行未单独保存解释器和依赖版本锁文件，不能把后续环境追认为原运行环境。2026-11-21复核环境为Python 3.12.9、NumPy 1.26.4和PyTorch 2.6.0，仅用于说明当前复核条件。

### 深圳路网外部场景补充证据（2026-11-26）

- `shenzhen_dynamic_formal_20261126/`收录表5-9的协议、逐例轨迹与分析。
- `../experiments/real_demand_calibration_20261126/`收录表5-10及静态代理实验的协议、证据和原始数据哈希。`transfer_ablation_v1/`收录单计划补充对照，复算入口为`analyze_transfer_ablation.py`。
- `../experiments/audit_v2_20261126/`下的`equal_budget_formal_n50/`和`equal_budget_formal_n100/`收录表5-3的等时限证据。
- `../experiments/neural_sensitivity_20261107/grid_formal_20261123/`收录图5-5的13组结果与分类绘图数据。
- `../experiments/shenzhen_low_carbon_20261119/matched_formal_20261126/`收录表5-4的128个匹配反事实场景。配对时效与能耗重计价见`service_energy_reaudit.json`。

### 动态车次账本独立复核

`verify_dynamic_trip_ledger.py`读取冻结日志，逐车次重建发车前承诺、实际取送和返场履约。运行命令为`python3 verify_dynamic_trip_ledger.py`。输入包括确定性主实验640条、组件消融64条、承诺预算128条、随机交通及无扰动对照2928条，以及深圳路网、GPS代理正式对照和事后组件对照各96条，共4048条日志记录。计数包含64条既有策略的匹配复跑，其用途是核验再现性，统计分析以各实验规定的场景或实例为单位。

### 单轮预算与最低完成量补充对照

- `dynamic_budget_threshold_protocol_20261127.md`给出比较对象、预算计时边界、冻结首要比较与门槛因子。
- `run_dynamic_budget_threshold.py`读取或生成冻结场景，保存每个策略的事件、预算耗时和审计结果。配对复算入口为`analyze_dynamic_budget_threshold.py`。
- `check_dynamic_budget_regressions.py`覆盖非法账本、发车承诺和取送车次篡改，以及触发预算截断后维持既有履约。
- `verify_dynamic_ledger_repair_legacy.py`读取已有日志重新核查物理事件。历史局部投影如带入上一趟完成记录，先以归档送达事件核对所属车次，再复算候选与结构计数。
- `dynamic_equal_epoch_budget_20261127/`包含64个场景的512条等预算轨迹及配对统计。
- `dynamic_trip_threshold_factorial_20261127/`包含32个场景的576条门槛对照轨迹、配对差与差中之差。非限时并行续跑入口为`resume_dynamic_threshold.py`，执行和等价性记录见`execution_resume.json`及`execution_resume_crosscheck.json`。
- `dynamic_ledger_repair_reaudit_20261127.json`记录4,048条原归档日志的物理复核和主实验重复出车回归。所测12条重新执行轨迹与其归档的3,200条事件逐条匹配。另见`dynamic_local_exact_coverage_reaudit_20261127.json`的5,997个投影复算结果。

### 随机交通等预算单计划对照

- `dynamic_stochastic_epoch_protocol_20261128.md`给出第5.10.3节首要指标、场景配对和两级自助方法。运行入口为`run_dynamic_stochastic_epoch.py`。
- `dynamic_stochastic_epoch_formal_20261128/`包含16个新合成场景的960条轨迹、场景与源码校验哈希、`analysis.json`和`verification.json`。复算入口为`analyze_dynamic_stochastic_epoch.py`，事件、随机路段键及闭场指标的独立核验入口为`verify_dynamic_stochastic_epoch.py`。

### 静态权重对照与认证器诊断

第5.3.2节的权重对照位于 `../experiments/audit_v2_20261126/ranking_diagnostic_n50/`，包含协议、逐场景动作序列、分析与源码指纹。同级目录中的 `run_ranking_diagnostic.py` 和 `analyze_ranking_diagnostic.py` 分别执行构造与独立重放。四订单动作穷举参照和边界见证分别由 `check_static_certificate_oracle.py` 和 `static_certificate_oracle_n4.json` 给出。

### 静态LNS初始化与敏感性重分析

- `../experiments/lns_initialization_20261202/`给出表5-11及图5-6的冻结初解、三个搜索种子与384次搜索记录。运行与分析入口分别为`run.py`和`analyze.py`，正式协议、原始结果、独立审计、质量轨迹与哈希保存在`formal/`。
- `../experiments/neural_sensitivity_20261107/reanalysis_20261202/`给出表5-12及图5-7至图5-9。归档分析入口为`analyze.py`，独立计数级复核入口为`verify_independent.py`，通过记录为`INDEPENDENT_REVIEW.json`。所有配对区间按32个场景计算，三个模型在场景内汇总。

### 追加分析的复算入口

- 单轮预算与邻域的交互：`analyze_budget_interaction.py` 从两组各32个场景的256条单计划事件轨迹重新计数动态完成量，逐场景比较两档重排增益，结果见 `budget_interaction_20261204.json`。
- 局部可行域与主计划见证：`verify_dynamic_local_exact_coverage.py` 对照归档源文件指纹，重建5,997个投影，并在同一状态中分别枚举主计划与全部保留计划。逐例证书见 `dynamic_local_exact_primary_20261204.json`。
- 场站成团限制：`analyze_threshold_rejections.py` 从576条轨迹重建车辆占用与待答复集合，并以动态完成量校验每组拒绝分母。
- 首次上车承诺：`analyze_promised_passenger_pickups.py` 把三组高压力轨迹中的首次公布时刻与实际取件服务逐人匹配，每组16个场景、每例30次交通复制。
- 首趟联动：`run_reserved_start_factorial.py` 生成四臂事件日志，`analyze_reserved_start_factorial.py` 复核逐趟账本、计算成对差和首趟剩余运力，`matched_reserved_starts.py` 按共同可行订单集合重新运行。配置、检查点哈希与结果保存在 `dynamic_reserved_start_factorial_20261204`。

### 预排车辆截止接单对照

运行 `evaluate_reserved_deadlines.py` 可在CPU上从归档首趟路线和原始场景重新生成全部四组对照。`reserved_deadline_results_20261205.json` 保存逐场景、逐策略的到期判定、首趟乘客上车时刻、履约计数和区间汇总。基线逐事件比较、完整路线审计与逐车次履约计数均在运行时执行。

## 2. 附录压缩原则

- 正文已经给出的中心数字不在附录重复解释，只提供实例级明细和审计证书；
- 负结果只保留能够界定最终方法选择的分支，不把全部调参历史写成研究发现；
- 每个附录表必须标明独立分析单位、样本量、随机种子和区间口径；
- 随机交通复制不得计作独立实例；
- 所有“最优”“显著”“保证”等词必须与相应证书、检验或适用范围绑定。
