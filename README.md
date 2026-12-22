# 面向客运服务保障的需求响应式公交客货运力共享与动态调度研究

2026 年 12 月 22 日研究快照。论文仍在审阅阶段。按以下顺序阅读。

1. [Gemini 详细提示词](thesis/00_先读_Gemini详细提示词.txt) · [导师要求 Word](thesis/01_导师要求_20261208_审阅副本.docx) · [七章初稿 Word](thesis/02_学位论文七章初稿_20261220_审阅副本.docx)
2. [章节与证据索引](thesis/08_项目导读_章节证据索引与交付节点.txt) · [导师要求、论文全文与参考文献文字版](thesis/09_全文检索_导师原文与论文正文及参考文献.txt)。公式、插图和版式以 Word 为准。
3. [第一至三章基础模型与参数](thesis/03_第一至三章_模型参数与基础算法.txt) · [第四章客运约束与可共享运力](thesis/04_第四章_客运约束与可共享运力.txt) · [第五章在途插单与重排](thesis/05_第五章_在途插单与动态重排.txt) · [第六章随机交通与补偿](thesis/06_第六章_随机交通与车次补偿.txt)
4. [12 月 21 至 22 日新增核查与配对复评](thesis/07_近两日静态研究核查与模型复评.txt)。将第四至六章的发现对应到第七章，逐条复核摘要与结论。

## 给 Gemini 的第一条消息

请从本仓库 thesis 目录读 00 的首轮委托。先说明实际读到哪些文件，按 01 第四部分核查 02，无法解析 Word 时读 09。用 03 至 08 对照章、节、表号与实验条件，区分原稿、事后核查和待验证建议。优先列出影响中期答辩的三项问题，给出可以替换到第四章、摘要和 7.1.1 的文字。保留负向结果。仅凭路径无法证明已读文件或已运行实验。

[精简阅读分支](https://github.com/likkkyu/DRT-Passenger-Freight-Thesis/tree/gemini)只含本页和十份交接文件。[主分支](https://github.com/likkkyu/DRT-Passenger-Freight-Thesis/tree/main)另有研究档案和代码。

## 研究资料导航

| 要查的问题 | 入口与核对顺序 |
| --- | --- |
| 第三章的模型、约束、奖励和 575 的来源 | [模型说明](MODELING.md) · [参数追溯](experiments/thesis_stage1_20261221/PARAMETERS.md) · [第三章复查](experiments/thesis_static_ch3_trace_20261222/README.md) |
| 静态策略的训练、决策和评估 | [训练入口](run_training_optimized.py) · [网络](nets/attention_model.py) · [状态与可行动作](state_mcvrptw_v2.py) · [成本函数](problem_mcvrptw_v2.py) · [评估](evaluate_model.py) · [基线说明](BASELINES.md) |
| 100 单和 200 单的权重选择 | [权重及摘要值](experiments/static_lineage_audit_20261221/checkpoints.csv) · [配对方案](experiments/thesis_pair_20261221/README.md) · [结论](experiments/thesis_pair_20261221/RESULTS.md) · [全部对照](experiments/thesis_pair_20261221/final/summary.csv) · [奖励试验](experiments/thesis_reward_20261221/README.md) |
| 第四章的客运承诺和既有车次 | [第四章复查](experiments/thesis_static_ch4_trace_20261222/README.md) · [表 4-2a、4-7a](experiments/fleet_chain_20261219/核算结果/) · [车次供给](experiments/fleet_supply_20261219/) · [货运时窗](experiments/thesis_static_freight_flex_20261222/) |
| 第五章的动态插单与重排 | [场景与代码](experiments/ch5_20261210/) · [稳定性](experiments/ch5_stability_20261211/) · [深圳路网复核](experiments/sz_confirm_20261218/) |
| 第六章的交通扰动、履约风险与补偿 | [配对结果](experiments/ch6_20261211/) · [联合试验](experiments/ch6_joint_20261211/) · [预算与规则](experiments/ch6_budget_20261213/) |
| 第七章结论及中期准备 | [实稿审阅记录、公式源文件和模拟质询](deliverables/学位论文_20261209/) · [前期动态研究与核验](thesis_research_20261107/) · [历史稿与汇报文字](history/) |

100 单和 200 单各有 32 个开发场景。100 单暂留第 10 轮。200 单第 7 轮的准时货单增加，同时用车趟数和里程也增加，仍需独立确认。不得据此推断新增车次减少。区分总趟数、原客运车次承货、新增车次，以及乘客是否被替换。历史稿题名与结论可能已变，使用前先查 01、02 和 07。

## 版本与复核范围

- 本仓库从工作目录独立导出。代码包含历次试验快照，按具体目录的协议、随机种子和预算解释数据。当前根目录代码无法证明历史训练机使用了完全相同的版本。
- 历史 Word 和幻灯片提取正文并按内容去重，保留旧稿用于追溯。图片、公式布局、批注、引文域和讲者备注不保证可从文本恢复。当前两份 Word 是审阅副本，编辑仍以原作者保留的文件为准。
- 收录研究代码、分章结果与核验数据。排除原始出租车轨迹、私人配置、运维连接、原始日志、完整训练缓存、无关项目和原仓库历史。部分路径及身份字段已处理，旧目录内的校验表可能指向未公开文件。部分实验依赖外部数据、求解器许可或原计算环境，未做端到端重跑。
- [环境配置](environment.yml) · [项目结构](ARCHITECTURE.md) · [上游代码许可](LICENSE)。文稿尚未定稿，引用前请核实正式版本。

## 模型与文件校验

以下为静态模型与开发样本。100 和 200 单的 model_best_service 为复评参照，model_best 为候选。25 和 50 单按冻结输入清单定位。

- [artifacts/cloud_audit_20261029/n50_short_train_candidate_v3_rw0_cleanrepair_plus8_lr1e5/pomo_n50_optimized/model_best_service.pt](artifacts/cloud_audit_20261029/n50_short_train_candidate_v3_rw0_cleanrepair_plus8_lr1e5/pomo_n50_optimized/model_best_service.pt)
- [experiments/thesis_pair_20261221/n100_samples.pt](experiments/thesis_pair_20261221/n100_samples.pt)
- [experiments/thesis_pair_20261221/n200_samples.pt](experiments/thesis_pair_20261221/n200_samples.pt)
- [outputs_cloud/n25_sr_s1_warmup0_20260724_201223/pomo_n25_optimized/model_best_service.pt](outputs_cloud/n25_sr_s1_warmup0_20260724_201223/pomo_n25_optimized/model_best_service.pt)
- [outputs_cmp/n100_ours_rw1_fixed/pomo_n100_optimized/model_best.pt](outputs_cmp/n100_ours_rw1_fixed/pomo_n100_optimized/model_best.pt)
- [outputs_cmp/n100_ours_rw1_fixed/pomo_n100_optimized/model_best_service.pt](outputs_cmp/n100_ours_rw1_fixed/pomo_n100_optimized/model_best_service.pt)
- [outputs_n200_phaseC_rw1_e10/pomo_n200_optimized/model_best.pt](outputs_n200_phaseC_rw1_e10/pomo_n200_optimized/model_best.pt)
- [outputs_n200_phaseC_rw1_e10/pomo_n200_optimized/model_best_service.pt](outputs_n200_phaseC_rw1_e10/pomo_n200_optimized/model_best_service.pt)

[全部文件 SHA-256](SHA256SUMS) 覆盖主分支本次导出的全部文件，清单自身除外。在仓库根目录执行 `shasum -a 256 -c SHA256SUMS`。校验一致仅说明文件内容与本次发布吻合。

[17 份离线实验复核包的补充文件和来源校验值](review/README.md)按原包分组，便于回查第三至六章。
