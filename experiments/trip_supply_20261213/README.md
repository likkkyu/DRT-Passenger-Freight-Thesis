# 平峰车次供给与客运覆盖复核

供论文作者与导师内部核验。研究问题、样本和先后追加的检验见 protocol.md。全部路径以下述解压目录为准。建议在副本中运行，统计脚本会重新生成表格和 CSV。数字精度以未取整结果为准。

## 直接查数

- 表 6-25c、6-25d 见 tables.json 与 tables.log。执行 `python3 -I -B tables.py`，仅依赖标准库和包内结果。
- 执行 `python3 -I -B trace.py`，从 states.csv.gz 逐单分解两种供给下的达标变化，并与运行表核对。序列中的 x 表示未安排，0 表示已安排但未达标，1 表示已安排且达标。序列下标按 ids 一列的客单编号排列。每行前 3 个编号依次为排班范围、场景、交通复制。flex 为 0 表示保留站序，1 表示全车调整。
- runs.csv.gz 和 flexible.csv.gz 为两种排班范围各 5 760 次回放。full 为维持，less 为每场景少一趟。B1 仅载客，B2 途中保序预留 10 分钟，B3 途中重排预留 20 分钟。arm 标识接货规则，不能将 B3 与 B2 的差只归因于重排。
- 运行 `python3 -I -B stats.py` 和 `python3 -I -B stats.py flex` 复算配对区间、场景差额，再运行 `python3 -I -B economics.py` 检查按车辆时间补计成本的敏感性。环境为 Python 3.12.9、NumPy 1.26.4、pandas 2.2.3。intervals.csv 与 flex_intervals.csv 中 f 表示维持、l 表示少开一趟。interaction3 表示重排预留 20 分钟与仅载客两种规则下车次供给差额之差。pay 表示按交付扣除运费后的净支出，负差表示支出减少。文中以节省额表述时符号反转，区间上下界也互换。hours.csv 的 rate 是每车小时另计单价，计价不含客运收入。

## 规划核验

在包内执行 `python3 -B reassign.py` 可用脱离位置坐标的路程、时间窗和载荷还原保留站序的选线。完整范围先用 columns.py 和 routes.cpp 枚举（需 C++17），再用 reopt.py 与 certify.py 分别求解与核对，依赖 OR-Tools 与 PySCIPOpt。check_routes.py 关闭最短路剪枝重新枚举，对照保留候选。columns.log 每行记录场景、车次编号、遍历节点数、可行序列数和保留候选数。reopt.log、certify.log 及 flex 文件夹保存选线检验结果。最优性限于列出的路线生成条件和客运计划目标，不涉及随机执行和货运收益最优性。执行新一轮求解可能改变等值路线的选择。

## 在原项目中重放

原目录为 experiments/trip_supply_20261213。prepare.py 生成规划输入和主要文件摘要。operate.py 和 flexible.py 分别执行两套供给对照，需原项目、半合成样本及加速模块。sample 和 sample_flex 保留减班或重编的第 0 次交通复制的示例全过程，其他复制提供指标与客单状态。维持既有重编计划的原记录来自 experiments/promise_floor_20261213。paired_service.py 逐次重跑两套对照，核对全部记录后导出客单状态。该程序只用于核查，同一回放的再次运行不扩大样本。输入校验见 inputs.sha256。包内不包含出租车原始轨迹和项目的外部运行库。项目中 master.py、bounds.py 为早期求解诊断，仅部分完成，未用于论文，复核包不含这些诊断文件。
