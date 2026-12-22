# 第六章第 6.6 节与附录 D 复核

对应 2026 年 12 月 12 日跨日路速与承货成本检验稿。以下命令从复核包解压根目录运行，使用副本，避免覆盖原始结果。SHA256SUMS 是压缩时的文件快照。包内含项目半合成道路算例，仅供内部复核。未收录原始出租车轨迹或可识别的乘客资料。

## 先核验已完成的结果

本机测试环境为 macOS，Python 3.12.9，NumPy 1.26.4，pandas 2.2.3，SciPy 1.15.2，PyTorch 2.6.0，scikit-learn 1.6.1，PySCIPOpt 5.4.1。只有模拟部分涉及后四项依赖及 C++17。

```sh
shasum -a 256 -c SHA256SUMS
G=experiments/cost_boundary_20261212
E=experiments/dynamic_calibrated_20261212
python3 -B "$G/stats.py"
```

stats.py 从 runs.csv.gz 重建 summary.csv 及 days.csv，从 degree_review_20261212 的 levels.csv 和 time_cost.csv 重建 cost.csv。主试验的重计价与新路速压力试验相互独立。原主试验的复核文件另见既有六组动态调度及全篇复核归档。

## 核验外部路速

[数据描述](https://arxiv.org/pdf/1811.05320#page=5)与[作者仓库](https://github.com/lehaifeng/T-GCN/blob/master/data/sz_speed.csv)对应。上游 CSV 未随包分发。作者项目内保留 source/sz_speed.csv，外部复核时可将相同版本放在解压目录外，并将下方 SRC 指向该文件。Git blob 为 9f6331326e34f1e323b84fb91b781250c77a232c，SHA256 为 7f1b02a73c7ab2af75565e7922db246bed301da220121e02f324631ab263814e。若上游版本改变，以哈希为准。

```sh
SRC="$G/source/sz_speed.csv"
python3 -B "$G/profile_sz.py" "$SRC"
python3 -B "$G/verify_series.py" "$SRC"
```

按文件行序切为 31 组，每组 96 行。零时起算是工作假设。40 至 63 时段对应 10 至 16 时，留到 87 时段是为处理返场。正值不足的道路筛选只使用前 21 组的日间数据。在 90% 筛选下，按道路、时段取参照正速度中位数，再除以留出日同位置的正速度并跨道路取中位数。profile.csv 含四档覆盖率。window.csv 中 first=1、11 用于回放，15 仅作描述。发现序列跳变后补做短参照，不能当作预注册验证。verify_series.py 用独立下标复算两套各 480 个倍率，并核对全部分组收支与保本单价。

## 从事件重放抽样或全部复算

```sh
clang++ -O3 -std=c++17 -dynamiclib "$E/search.cpp" -o "$E/search.dylib"
python3 -B "$G/check_sample.py"
python3 -B "$G/check_sample.py" recent
```

抽样为场景 6 的复制 0 和场景 118 的复制 29，合计 60 次。log_sha256 对序列化的事件、首诺、决策及配置整体计算。不同工具链下若哈希不一致应进一步核对数值。全量重跑请使用另一份全新解压副本，先按上面命令编译，再执行以下命令。脚本默认跳过已有分片，归档不含重复分片。

```sh
mv -n "$G/runs.csv.gz" "$G/archived.csv.gz"
python3 -B "$G/replay.py"
python3 -B "$G/replay.py" recent
python3 -B "$G/stats.py"
python3 -B "$G/verify_series.py" "$SRC"
```

- 基础计划来自 sz_replan_20261212/plans.json，A 为原计划，B 为确认前重编。尾号 1 仅载客，2 沿既有乘客站序插入，3 可调整未冻结站序。B2、B3 另设 10 和 20 分钟返场余量。32 场景共 958 笔已接客单、171 个车次及 629 笔候选货单，固定车次，每轮至多 1 500 次试插。
- 货单发布种子为 26121200 加场景号，交通种子为 26121100 加场景号。复制编号为 3 × (day − 22) + trial，trial 取 0、1、2。相同场景和复制共享随机场，实际路段和进入时间可随决策而变化。
- paired 的公共倍率恒为 1，external 为第 1 至 21 组参照，recent 为第 11 至 21 组参照。路段乘数为均值 1、对数方差 ln(1.04)/2 的对数正态随机项，键按 30 分钟划分。公共倍率按驶入时段每 15 分钟查询。replay.py 中传入的 cv 参数用来切换公共倍率，不能解释为新试验总变异系数。不同于主试验的随机公共扰动。
- 逐次运行的事件在内存中独立核对后保留 28 800 行指标和哈希。每个模式、策略、余量组合有 960 行，分日为 96 行。表中 over 和 ok 分别按车次和客单加权，cargo 为闭场前交付量，both 为其中双窗达标量。full、timely 各取相应数量乘 8，扣除相对同计划仅载客新增车公里乘 1 和新增超时趟次乘 13.4，单位为元／场景回放。两种模式共用同一组十个留出日。
- cost.csv 为 10 种承货设置 × 6 种里程成本 × 3 档超时损失 × 2 档工时 × 2 种结算。threshold 是新增费用合计与可结算货量合计之比。net015 仅作假设单笔收入为 0.15 元的算术检查，不可把邹城快件的件价当作每笔任务报价。
- 正文图用 figures.py 生成。write.py、render.py、qa.py 记录本机 Word 生成及版面检查流程，依赖上版 Word、原项目交付目录、字体、LibreOffice、Poppler 和本机临时路径。它们不参与实验复算。原动态模块 README 仅供了解主试验，新实验以本说明为准。
