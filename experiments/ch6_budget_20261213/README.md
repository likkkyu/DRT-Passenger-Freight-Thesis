# 第六章固定车次试插次数与搜索顺序

2026-12-13。项目增量归档，仅供授权范围内复核。工作目录为 experiments/ch6_budget_20261213。原试验、代码与论文文件保留。本目录的压缩记录提供每次汇总、计数序列、接单时的候选和完整事件对象的摘要。未重复保存三万余份完整事件流。需要复算时从相同项目输入运行，核对 run_hash。

## 复核顺序

在原项目副本内使用 Python 3.12、NumPy、Pandas、PyTorch、SciPy。原 search.dylib 及本次 wide.dylib 为本机动态库，压缩包不含二进制。以下在 Mac 的项目根目录编译缺失的库，保留当前原件。

```sh
E=experiments/dynamic_calibrated_20261212
V=experiments/ch6_budget_20261213
test -f "$E/search.dylib" || clang++ -O3 -std=c++17 -dynamiclib "$E/search.cpp" -o "$E/search.dylib"
test -f "$V/wide.dylib" || clang++ -O3 -std=c++17 -dynamiclib "$V/wide.cpp" -o "$V/wide.dylib"
python3 -B "$V/inputs.py"
python3 -B "$V/seq_stats.py"
python3 -B "$V/oracle.py"
python3 -B "$V/case.py"
```

seq_stats.py 同时执行 analyze.py。只复算统计时直接使用 raw 和 order 归档。若需重新运行仿真，请在副本中另建空的 raw、order 目录，在 seq_stats.py 之前依次运行 experiment.py、sequence.py。两个入口检测已完成文件并跳过。调用的原始模型、路网测试集和第六章既有计划依赖原项目。原始任务列表与必要摘要见 scene_inputs.json 与 input_check.csv。

- experiment.py 沿用 dynamic_calibrated_20261212/simulate.py、accel.py 和 search.cpp。Online 保持固定车次、乘客归属、最初上车承诺、共同交通随机场及发布规则。标定函数参数由 sz_time_20261212/affine.json 读取。首发种子为 26128931 加场景号，交通种子为 26121100 加场景号，重复 0 至 29。原始 1 500 档无预留四组及 B 预留 10 分钟两组运行后直接比较全部事件、选择、承诺与计数。20 分钟两组由 degree_review_20261212/rows 的汇总核验。纯客基准不试插，使用原先匹配的 A1 和 B1。
- checklog.py 继承原独立逐事件复核程序，改用记录中的预算值检查上限与计数。验证每次接单的时点、冻结操作、保留乘客及原承诺、取送先后、载荷、交通冲击、返场和服务时刻，并汇总实际结果。oracle.py 另对八条指定记录以 Python 枚举核对加速器，详见 oracle.log。检查覆盖抽样记录，没有对全部三万余次运行逐候选双算。
- sequence.py 和 wide.cpp、wide_accel.py 实现同一笔待决货单的跨车保序优先检查。第一阶段只做保序，第二阶段只检查移动一笔尚未接取的原订单，两个阶段共享同一预算。缓存键包含阶段。选择仍按预计返场、里程、车辆编号和站序排序。改变检查次序的附加试验为事后诊断。最高档 960 对记录的事件摘要、汇总、试插次数和接受选项全部一致。相同回放间的共同随机场不表示访问不同路段会遇到完全相同的路时。
- 原始动态输入清单与当前代码、记录等选定文件逐个对照共 2 138 项，其中 ch4_factorial_20261211/runs.json 的哈希不同。该文件为早期实验复跑过的第四章汇总。原校验值和现值均已留存，不声称原文件已恢复。本试验保存所用的场景、客运参照和货单集合。第六章 5 760 份事件级复跑及 7 680 条汇总比对通过，其中前者包含在后者内。这个结果不补足第四章原计时。
- analyze.py 在同一场景和交通复制内配对。每档 960 次回放，各 5 130 个车次观测和 28 740 个客单观测。先对 32 个场景重抽，再在每个抽中场景内重抽 30 次交通复制，重复 10 000 次，种子 261212。比例逐次用合计分子除以合计分母。区间为 2.5% 与 97.5% 分位数，未校正多重比较，未重新抽取路时标定数据。每个比较均按同一重抽样本取差。
- levels.csv 为 32 种条件的均值与比率，intervals.csv 含水平值、对纯客、对原预算、对零预留、重排与保序差及该差相对原预算的变化。sequence_levels.csv、sequence_ci.csv 为改序结果。runs.csv.gz 和 sequence.csv.gz 为逐次复算记录。表中 cargo 表示闭场交付，both 为双窗按时交付，over 为单趟超时率，ok 为客运综合达标率，late 为上车超过首次承诺 5 分钟的比例，百分数差为百分点。full 和 timely 分别按交付及按双窗计费，每笔 8 元扣新增里程每车公里 1 元及新增超时每趟 13.4 元。未计额外工时。caps 为用尽预算的决策轮数，tries 为全场景累计试插数。耗尽当次候选按原截止规则不再加入候选集。
- case.py 在满足“主顺序未交付，调整后仅一笔交付并达标，保序也有一笔达标”的样本中按场景与复制编号取首例，记录首次出现该接单机会时的检查顺序。该例用于展示机制，不能用作频率估计。
- revise.py、render.py、qa.py、validate.py 为制稿及复核脚本，依赖原稿及其早期版本、Python 文档环境、LibreOffice、Poppler、原字体配置，制稿临时目录为 /tmp/ky_budget13。单页对照使用 /tmp/ky_sources13 下的原 PDF 以 75 dpi 导出的 page-001.png 至 page-133.png。验证日志见 qa.log、validate.log，统计复核不依赖 Word 环境。
