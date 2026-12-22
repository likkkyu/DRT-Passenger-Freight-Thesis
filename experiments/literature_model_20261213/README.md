# 承货履约与模型复核

2026-12-13。资料包为项目增量，保留在项目 experiments/literature_model_20261213 下运行。含匿名化场景编号和订单状态，仅供项目授权范围内复核。没有论文原文、完整轨迹或用户凭证。

## 数值复核

1. 在含 PyTorch、Pandas、NumPy 的 Python 环境执行 python3 -B match.py。读取 deliverables/学位论文_20261209 下原六组动态调度压缩档及 experiments/shenzhen_real_road_20261112 的 128 场景道路测试集，两个文件的 SHA-256 见 match.log。只选交通变异系数 0.20 的 9 600 条记录，排除 192 条无扰动记录。每次核对客单集合、货单发布、接单、取送、闭场和双窗汇总。收支使用归档 runs.csv 的公里数、超时车次与复核过的货量，不声称重新测得路时。
2. order_status.csv.gz 按场景、复制、货单编号记录十个组别。R 表示预留 10 分钟，N 为未接，C 为接单但未在闭场前完成，L 为交付未满足双窗，Y 为交付且满足双窗。判定时间为取件开始、送件到达和送件作业完毕，容差 0.006 分钟。pairs.csv 中 YL 为交付、Y 为双窗达标。运行 python3 -B verify_pairs.py 独立汇总配对状态和两层区间，by_order.csv 逐货单给出 30 次复制中的变化方向。区间为百分位法，不对 18 870 个重复观测单独抽样。
3. python3 -B tiny.py 调用项目 thesis_research_20261107 下的 dynamic_suffix.py 和 dynamic_travel.py。以四单、各弧 4 分钟、作业 3 分钟、统一窗宽 360 分钟构造测试输入。输出列为执行前缀、全排列数、先取后送数、路线合规数、叠加第 3 单上车时刻限制后的数量。固定下一站时直接使用已知到达时刻。上车承诺由外围过滤，程序核心只校验路线硬约束。测试与代数判别逐序列比对，另验证漏送、重复取件与先送后取。
4. citations.py 使用 python-docx、Zotero 只读元数据快照和原稿，核对 37 个域的 35 条记录，见 citations.csv。revise.py、render.py、qa.py 与 report.py 为本机制稿记录，依赖两份原稿、原项目字体配置、LibreOffice、Poppler、Pillow、pdfplumber 及 /tmp/ky_sources13 工作目录。qa.py 的可视差异比较还使用上版 PDF 以 pdftoppm -png -r 75 生成的 /tmp/ky_service13/page-001.png 至 page-133.png。复算结果不需要排版环境。全部输出均应在副本目录复现，避免改写留存记录。

## 论文依据与阅读范围

文献编号同 Word。以下为本轮实际复核的原文段落或摘要。Zotero 分块编号仅用于本机定位，不等同于出版页码。其余条目本轮只核字段，未据此对全文覆盖、引用样式合规或原文一致性作保证。

| 编号 | 证据位置 | 用途与边界 |
|---|---|---|
| 4 | 9PRFCFMP，Zotero 期刊摘要 | 农村公交电商共运同时涉及路线和车次，不把案例节约额代入深圳算例 |
| 11 | 6JIHZHH4，期刊摘要与附件分块 11、19、33 | 区分联合安排与给定客运路线的货运插入。附件含工作论文版本，引用时采用期刊题录，不沿用工作稿页码 |
| 12 | [Fehn 等，出版页与公开稿线索](https://www.sciencedirect.com/science/article/pii/S0965856422003317) | 载客期间办理包裹的权限与实际同行是不同指标 |
| 13 | [Calabrò 等，TRID 摘要](https://trid.trb.org/View/2682763) | 核对货量和乘客时间窗弹性；不将不同会议版本混作同一页码 |
| 14 | [Sadrani 等，作者机构条目](https://research.utwente.nl/en/publications/optimizing-integrated-passenger-freight-transport-in-demand-respo/) | 核对错峰与成本节约的适用条件 |
| 18 | XD6ZWZPX，附件分块 33、25、8 及摘要 | 有通知时刻及延后限额，不能表述为完全禁止调整。本文 5 分钟为试验设置 |
| 19、20 | TVHHJ6YY、F3NLPZ3L，附件摘要 | 分别考察多计划插入、绕行与接受概率。本文没有估计本地乘客意愿 |
| 21 | [Bosse 等，期刊摘要](https://ideas.repec.org/a/eee/ejores/v309y2023i1p399-408.html) | 只按当前需求共享可能劣于分运，结论有场景限制 |
| 25 | KP2XFT9Y，附件分块 9、14、33 | 两阶段补救及时间窗、在途违约损失。本文的配对回放不等于求解该模型 |
| 26 | I8EP9J3P，附件分块 3、33、34 | 逐站机会约束与联合机会约束的差别；本文的车次超时率并非全路线联合失约概率 |
