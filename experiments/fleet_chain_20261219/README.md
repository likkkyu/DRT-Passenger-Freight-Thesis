# 学位论文车辆接续与履约验证

2026 年 12 月 19 日。仅限研究项目内部留档。完整论文与匿名预检稿均在项目的 deliverables/学位论文_20261209 目录。论文以 Word 目录校正副本为底稿，原文件的 SHA-256 及两份新稿的指纹见 verify_delivery.log。

## 先看哪几处

- 第三章表3-3a区分各批场景。第四章表4-2a与表4-7a复核既有路线。第五章表5-9和前后文字将交付与双窗达标分开。第六章第6.5.8节用原有供给对照计算维持服务的支出，第6.5.9节另按固定车队核验接续，表6-26a比较结算门槛。附录 K 有区间及场景 41 的逐趟记录。
- 本机 Word 第6.5.9节从正文第 89 页开始，附录 K 从第 117 页开始。两份文件均可在书签中跳转至 DutyConnections、AppendixA 至 AppendixK。不同软件、字体和打印设置会改变分页。
- 主样本重排保护相对重排无保护，300 次接续少晚发 78 次，达标客单净增 357 次，双窗达标货量减少 82 笔。按交付每次结余差为 0.170 元，95% 配对区间为［−0.064，0.481］元。补充样本同一差值为 −0.228 元，区间［−0.557，0.059］元。两批均对客运有改善，不能据此推断稳定增收。
- 每次指一个场景的一次交通复制。车辆数按各场景计划分别确定后求和。复制造成的客单观测不能当作更多独立乘客。计时变量取各趟实际出入场时间差之和，含趟内等候，不含趟间停场，不能直接当作司机薪酬。减班与维持的原有比较未同时施加固定接续。

## 实验记录

| 对照 | 条件与文件 |
|---|---|
| 主样本 | protocol.md 规定 32 个场景、30 次交通复制和 5 个方案。名义时刻来自 sz_replan_20261212。duties.json 保存固定配车。raw 有 960 个五组合并事件文件。 |
| 补充样本 | validation.md 记录看到主样本结果后开展的同源检验。wtc_guard_20261214/fixed.json 的另外 96 例中，44、119 未找到合规客运计划，保留排除原因。duties94.json 与 raw94 对应 94 个场景和 2 820 个合并事件文件。 |
| 结果 | paired_levels.csv 含两批分组实绩、相对纯客的车公里、车分钟、收支与保本价。paired_intervals.csv 含 72 项配对差与 95% 区间。paired.log 方便直接阅读。 |
| 独立检查 | check.py、check94.py 按事件计算的逐次结果在 audit.csv.gz、audit94.csv.gz。check.log、check94.log 含与既有独立出场归档的比较。stats.py 是主样本的另一条复算路径。主样本 36 项估计及区间已交叉对照。 |
| 执行 | 本机 CPU，4 个工作进程。full.log 与 full94.log 记录正式批次进度。首次受限环境下初始化未成功，chain.log 为空，不计入正式运行。test.log 与 test94.log 是加速及未加速路径的一致性检查。 |
| 前章 | 复算说明.txt、核算结果目录、check_ch5_transitions.log 和 check_ch5_trials.log 对应第四、五章。两章为归档复算。既有第四章四组 runs.json 曾有一次哈希差异，见上一轮 degree_review_20261219 的 check_archive.log 及审查报告。按归档路线和提案次数复核，不据此重建早期逐次墙钟耗时。 |
| 论文 | revise.py 根据指定底稿生成修订稿，blind.py 另做匿名副本。word-pages.applescript 仅在本机临时目录对指定工作副本只读分页。toc.py 按 word_initial.log 校正显示值。word_final.log 为重新打开后的实测结果。verify_delivery.py 核验原稿指纹、两版内容、表格数值与目录。 |

B1 为纯客。B2 保序预留 10 分钟，B3 重排预留 20 分钟。后缀 G 表示在同一配置下增加接续保护。保护差值应看 B2G−B2 或 B3G−B3。B2 和 B3 同时改变两项条件，不能单独识别重排效应。主账为每笔 8 元、每车公里 1 元、每超时趟 13.4 元。保本价另用未舍入的 1.001872 元／车公里。每车小时加计 10 元只作敏感性分析。

## 复算

在项目根目录执行。以下命令使用本机已安装的 Python 环境。重算读取归档，新结果写到临时目录。涉及原项目的 PyTorch、NumPy 和 pandas 依赖。不要以优化模式关闭断言。

~~~sh
E=experiments/fleet_chain_20261219
A=/opt/anaconda3/bin/python
P=$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3
T=$(mktemp -d)
"$A" -B "$E/verify_ch4.py" --out "$T/ch4"
"$A" -B "$E/check_ch5_transitions.py"
"$A" -B "$E/check_ch5_trials.py"
"$A" -B "$E/check.py" --csv "$T/audit.csv.gz"
"$A" -B "$E/check94.py" --csv "$T/audit94.csv.gz"
cp "$E/intervals.csv" "$T/"
"$A" -B "$E/paired.py" --source "$T" --out "$T/new"
cmp "$E/paired_levels.csv" "$T/new/paired_levels.csv"
cmp "$E/paired_intervals.csv" "$T/new/paired_intervals.csv"
"$P" -B "$E/verify_delivery.py"
shasum -a 256 -c "$E/SHA256SUMS"
~~~

完整重跑应在项目副本中另建邻接目录，例如 experiments/fleet_chain_repeat，并放入 schedule.py、chain.py、run94.py、stats.py 和空的 raw、raw94 子目录。先后运行 schedule.py、chain.py test、chain.py、run94.py prepare、run94.py test、run94.py、stats.py。已有日志会被识别并跳过。独立检查器默认读取正式归档，检查另一次试验需相应指定原始日志路径。输入涉及原项目路网、重编计划、标定参数、动态仿真与加速模块。保留这些相对位置。未新增模型训练，也未使用 GPU。

## 阅读边界

两批均为同一路网与生成机制的半合成场景，未取得新的独立公交运营日或司机工资、货运合同数据。独立核验覆盖已选候选、车辆事件与日志预算，未穷举所有被拒候选。区间按场景和交通复制成对重抽，未对多次比较或标定误差另行校正。第四章增补候选用于检查可行下界。

实名稿保留 Zotero 域和原有待补引批注。旧编号 24 对应的待补全文不作为新证据。匿名预检稿去除身份信息及引用域指令，保留 38 条可见参考文献。正式送审前仍需校对本届模板、实名稿待填字段、参考文献中网络来源的实际访问日期及学院匿名规则。后续修改从实名稿继续，避免在匿名稿编辑引文。归档和脚本含本机路径，仅共享经核准的论文副本。
