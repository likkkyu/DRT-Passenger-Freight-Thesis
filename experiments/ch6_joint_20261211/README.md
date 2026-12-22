# 第六章联合实验与复核

本目录对应《第六章随机交通联合实验稿》表6-3a至表6-3c、表6-6至表6-8及图6-2。运行时保留仓库目录关系。使用原项目 Python、PyTorch、NumPy 环境，绘图需 Matplotlib 及宋体。所有运行使用 CPU。

## 数据与统计单位

- raw/joint_场景_复制_变异系数百分数.json.gz 共 1,920 份，各含四个策略。raw/reserve_场景_复制_20.json.gz 共 960 份，各含三档在途裕度。test 文件仅供零裕度筛选核验，排除在统计外。
- runs.csv 每行是场景、复制、扰动和策略的一次组合。cv 为百分数。0 档来自第五章 5 次计时重复，其余两档每场景 30 次交通复制。独立需求单位为 32 个场景。各场景 50 单，其中 24 至 26 单动态发布，32 个场景共 800 单。
- D1-SP 为保序，D2-SP 为重排，后缀 -5 表示保护首次上车时刻。R5、R10、R20 在 D2-SP-5 基础上对新增在途候选放大路时。零裕度复用高扰动 D2-SP-5。5 分钟承诺保护与 5% 路时裕度分别作用于承诺和剩余行程。
- dyn 为闭场前动态完成量，dynF 为其中货单，dynOK 为其中双窗达标货单，allOK 为全天双窗达标货单，activeF 为途中接入货单。joint 为计入双窗、闭场及乘客在途上限的达标量。over5、ride 分母为 pax，long、late 分母为 trip，over50 分母为 epochs。km 为车公里，mins 为各趟车运行分钟之和，maxms 为该次运行最长决策毫秒数。
- caseNom、caseEarly、caseLast 互斥，分别对应表6-3c后三列。activeCargo 表示途中接货车次。avoided、emerged 按原站序移除途中新增货单后重算，代表超时转按时、按时转超时。仅限当趟，不改变后续决策。
- means.json 记录均值、汇总率及总数。paired.json 的 A>B 表示 B 减 A，依次给出点估计和 95% 区间上下限。omit 字段表示原超时率减移除后超时率。contrast.json 对比保护组重排增量，高扰动减零扰动或中扰动。tails.json 提供 P50、P95、P99 和最大值；paired 项为共同客单数及上车时刻、在途、正延后变化均值。
- prices.csv 单独使用 32 个道路场景。P 为仅客，M 为固定分钟，A 为比例百分数。300 组网格和 1 组正文示例各 7 行。loss 为全部运行亏损比例，lossIfDelivered 仅统计交付了货物的运行。best 按同价格下样本平均收支最高标记。均为假设价格。

## 复算

在本目录执行以下命令。run、reserve 自动跳过已有压缩记录。若需新计时试验，请复制实验脚本到同级新目录并建立空 raw 子目录，以免混用记录。计时截止受机器负载影响，服务集合可能小幅变化。文稿解读针对本次固定日志。

```sh
bash batch.sh run
bash batch.sh reserve
python audit.py
python summarize.py
python contrast.py
python economy.py
python figure.py
```

原始首趟与零扰动记录在相邻的 ch5_stability_20261211 目录，固定道路回放在 ch6_20261211 及 ch7_20261211 目录。固定分钟收益差区间由 ch6_review_20261211/check.py 计算。原有 16 场景主对照单独保留在 revision_20261211，未并入联合实验。write.py 按本次结果写入 Word，comparison.txt、tradeoff.txt 和 conclusions.txt 为配套正文。数据更新后须重新核对文字。
