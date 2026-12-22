# 学位论文数据、代码与复现性声明草案

**日期**：2026-11-26（基于11月21日版本更新）  
**状态**：本地证据已完整盘点；公共仓库、永久标识符、作者字段和发布许可尚待确定  
**适用对象**：有限车队客货共运在途动态插单学位论文

## 1. 数据边界

本论文主实验的订单实例、动态释放过程、交通扰动和事件轨迹由项目内合成生成器与离散事件模拟器产生。深圳补充场景使用OpenStreetMap真实道路拓扑，公开TransBigData出租车GPS示例仅在本地提取匿名粗粒度OD及时段代理分布；其生成实例不包含真实乘客记录、个人定位轨迹或实际个体订单。原始第三方GPS不随项目重新发布，来源及哈希另存。道路场景距离为OSM最短路公里，不能当作实测车辆里程。

论文证据及其归档入口如下。

| 数据族 | 支撑内容 | 当前权威入口 | 正式规模/状态 | 建议公开路线 |
|---|---|---|---|---|
| 确定性正式确认 | D0、D1-SP、D2-MP及MDW分层比较 | `dynamic_factorial_confirmation_*_v2/`、`dynamic_factorial_confirmation_analysis_v1.json` | 5臂、640条轨迹，约23.27 MiB | 公共持久仓库 |
| 活动插单与运营重建 | 活动/行驶中插单、距离、混载、答复和计算时间 | `dynamic_insertion_metrics_v1.json`、`dynamic_operational_metrics_v1.json`及相应协议 | 由正式640条轨迹重建 | 与正式确认同一记录 |
| D2组件消融 | D1-SP、D2-SP、D2-MP2、D2-MP4 | 4个`dynamic_d2_component_ablation_*`正式目录及分析/验证JSON | 64条轨迹，约3.77 MiB | 公共持久仓库 |
| 随机交通确认 | M/H交通下D1、D2、B10及确定性控制 | 9个`dynamic_stochastic_confirmation_*`目录及分析/验证JSON | 2,880条随机轨迹+48条控制，约3.04 GiB | 公共持久仓库；压缩分卷 |
| 随机交通等预算单计划对照 | 高压随机交通下D1-SP、D2-SP的50 ms比较 | `dynamic_stochastic_epoch_formal_20261128/` | 16个独立场景，每例30个配对复制，共960条轨迹，约90 MiB | 公共持久仓库 |
| 承诺预算外部验证 | B=0—30与无约束端点 | 8个`dynamic_commitment_budget_external_*`目录及分析/验证JSON | 128条轨迹，约251.22 MiB | 公共持久仓库 |
| 图表与局部参照 | 正文图、表、局部完整重排和N8完美信息参照 | `figures_dynamic_*`、`tables_dynamic_thesis_v1/`及相应验证文档 | 图表源CSV、矢量图、位图、manifest与局部证书 | 与论文数据同一记录或关联记录 |
| 深圳道路补充验证 | 实际拓扑及GPS匿名代理需求边际 | `shenzhen_dynamic_formal_20261126/`、`../experiments/real_demand_calibration_20261126/formal_dynamic/`与各分析 | 两批32例、各96条轨迹 | 仅发布合成实例、聚合统计及事件日志；原始第三方GPS仅引用来源 |
| 静态等时限及需求代理对照 | 神经构造、优化插入与共用LNS | `../experiments/audit_v2_20261126/equal_budget_formal_n50/`、`equal_budget_formal_n100/`、`../experiments/real_demand_calibration_20261126/formal_static/` | 等时限62个场景、248个终解，需求代理32个场景、128个终解 | 归档场景、冻结协议及审计摘要 |
| 静态共享运营反事实 | 固定接受集合下的里程、用电与情景排放 | `../experiments/shenzhen_low_carbon_20261119/matched_formal_20261126/` | 128个配对场景 | 归档聚合统计、配对结果及参数 |

上述核心正式证据未计入开发期预检、参数筛查、被元数据门阻止的空失败目录和历史探索实验。后者可作为可选审计包保存，但不应与论文中心数据混装为一个无说明的5.8 GiB目录。核心公开包应保留每个正式臂的`cases.json`、`cases.pt`、`protocol.json`、`rows.jsonl`、`summary.json`和`source_snapshot/`，以及分析、验证、制图脚本和输出哈希。按当前未压缩文件计，核心数据约3.3 GiB。

## 2. 当前可用性判断

当前证据在本地工作区中完整存在，正式轨迹、协议、源码快照、分析结果和验证哈希能够相互闭合。然而，`thesis_research_20261107/`目前未形成带永久标识符的公共数据记录；现有Git远端是移动的软件仓库入口，且论文研究目录在当前工作树中未被正式版本跟踪。因此，本稿不能写成“数据已公开于GitHub”，也不能虚构DOI、登录号、发布版本或审稿私密链接。

根目录`LICENSE`为Wouter Kool 2018年的MIT许可文本。它说明既有仓库代码的许可背景，但不足以自动确定本论文新增代码、合成数据和事件日志的最终发布权利。公开前需要作者/培养单位确认新增代码的软件许可和合成数据的数据许可，并在仓库记录中分别标注。

原始正式运行没有单独保存解释器与依赖版本锁文件。正式臂内部保存了运行时源码快照，足以核对实现字节；`thesis_revalidation_environment_20261121.yml`记录2026-11-21复核使用的Python 3.12.9、NumPy 1.26.4、PyTorch 2.6.0、SciPy 1.15.2、Matplotlib 3.10.0、Seaborn 0.13.2和scikit-learn 1.6.1。该文件只能作为当前复核环境，不能追认为原始正式运行环境。

## 3. 当前论文草案可采用的中文声明

> 本论文主要使用项目内合成生成器与离散事件模拟器；深圳补充场景采用OpenStreetMap道路拓扑和公开GPS示例匿名聚合代理分布。生成订单和事件轨迹不包含真实乘客记录、个人定位轨迹或个体GPS端点，原始第三方文件仅保留本地并引用公开来源。支撑正文结果的正式实例、逐事件轨迹、分析结果、图表源数据、源码快照和独立验证文件已在项目证据档案中保存。截至本稿形成时，公共仓库记录及永久标识符尚未确定，因此本文不将本地文件路径表述为公共获取渠道。公开归档后，应以最终仓库名称、版本和永久标识符替换本声明，并保持数据记录与论文所列哈希一致。

这段文字适用于当前内部草案和导师审阅版。正式提交版若学校要求公开获取路径，必须先完成仓库存储和标识符分配，不能保留“将来上传”作为最终状态。

## 4. 归档完成后的英文模板

### Data Availability

> The generated request instances, request-release streams, stochastic travel-time realizations, event logs, analysis results and figure source data supporting this thesis are available in **[REPOSITORY]**, version **[VERSION]**, under **[DOI OR PERSISTENT IDENTIFIER]**. The Shenzhen supplemental scenarios use OpenStreetMap road topology and coarse demand distributions derived from a public TransBigData taxi GPS sample. The archive includes generated scenarios and aggregate statistics. The original third-party GPS records are cited at source.

### Code Availability

> The source code for the event-driven simulator, D0/D1-SP/D2-SP/D2-MP algorithms, suffix-feasibility replay, independent event audits, statistical analyses and figure generation is archived in **[REPOSITORY]**, version **[VERSION]**, under **[DOI OR PERSISTENT IDENTIFIER]**. The archived formal-run directories include the exact source snapshots used for each treatment arm. A separate environment file records the 2026-11-21 revalidation environment; it is not presented as the exact environment of the original formal runs.

## 5. 仓库与数据集引用计划

优先选择能够提供DOI、版本、公开landing page、大文件支持和审稿私密链接的机构仓库或可信通用仓库。Zenodo、Figshare、OSF或学校机构仓库均可作为候选，但本文件不替作者预先指定最终平台。GitHub可以保存开发代码，正式引用应指向固定发布版本及其持久归档记录，而不是移动分支。

推荐数据集题名：

> **Synthetic instances, event logs and source data for finite-fleet en-route dynamic insertion in integrated passenger–freight transportation**

归档后参考文献格式：

> **[AUTHOR/CREATOR]** (2026). *Synthetic instances, event logs and source data for finite-fleet en-route dynamic insertion in integrated passenger–freight transportation*, version **[VERSION]**. **[REPOSITORY]**. **[DOI/IDENTIFIER]**.

## 6. 发布前必须完成的事项

1. 确认作者姓名、ORCID（如有）、培养单位和数据记录责任人；
2. 选择持久仓库并取得DOI/登录号或可供评阅的私密记录；
3. 确定新增代码许可与合成数据许可，避免直接沿用无法覆盖新增成果的旧版权文本；
4. 将核心正式证据按“数据—代码—图表源数据—文档”分层打包，并为约3.04 GiB随机交通日志采用仓库支持的压缩或分卷方式；
5. 为每个包提供文件清单、SHA-256、变量/单位说明、协议、随机种子、生成—分析—制图映射和版本号；
6. 在仓库外测试下载、解压、验证脚本和匿名审稿链接；
7. 将正文中的占位字段替换为真实仓库名、版本和永久标识符，并增加正式数据集引用。

## 中文核对

- 当前没有可写入论文的公共DOI、登录号或固定发布版本；
- 主实验和新增模拟输出可按合成数据归档；第三方GPS示例仅保留本地、公开匿名聚合指标和合成场景，发布前仍核对来源许可；
- 根目录旧MIT文本不能代替对新增代码和数据发布权利的确认；
- 原始运行环境不可事后精确恢复，论文应保留“源码快照可核对、当前复核环境另行记录”的准确表述；
- 完成上述七项后，本文件第4节可直接替换为最终Data Availability和Code Availability声明。
