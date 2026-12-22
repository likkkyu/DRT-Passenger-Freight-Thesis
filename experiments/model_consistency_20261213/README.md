# 固定排班承货边界与动态履约的复算

限内部复核。含原实验输入与日志，未经许可请勿外发。工作目录为复核包解压根目录。先校验 SHA256SUMS。对照实验复算所需 Python 3.12、NumPy、pandas、PyTorch 与 clang++（C++17）。为保护原始归档，在解压副本上运行。

```sh
J=experiments/model_consistency_20261213
python3 -B "$J/gap.py"
python3 -B "$J/independent.py"
python3 -B "$J/verify.py"
python3 -B "$J/pair6.py"
```

第四章使用 road_native_formal_test_v1_seed2026111401_n128.pt、formal/protocol.json 的 32 个场景及先前的 joint.json、shift.json。每站作业 3 分钟，单趟 180 分钟，闭场 360 分钟。无随机抽样，无时间截断。gap.py 先按松弛下界筛选插入位置，再按原矩阵递推，逐车合并不重复货单的集合。independent.py 用原场景乘客路线生成输入，编译 traverse.cpp，直接递归候选站点。verify.py 独立回放并按笛卡尔积核对结果。gap.json 为逐车见证路线，results.csv 中 lim 是同取值的两项客运限额，tol 为核验容差，base 和 baseok 是顺序插单完成量和达标量，maximum 是枚举最大完成量，timely 是单独求得的最大达标量，timely_at_max 是取最大完成量时的最多达标量。送点迟到允许完成但不计达标。changed.csv 的 trip 从 0 起，正文第 5 趟对应 4。见证路线没有优化里程，不能从等量路线中推导最低成本。

第六章的 pair6.py 基于 degree_review_20261212/passenger_audit.py，读取嵌套的原六组 ZIP，核对 748 个估计和区间并按首次承诺逐单配对。原场景抽样与交通复制两级配对，种子 261212。events6.csv 的 key 末尾 R 表示预留 10 分钟。dov 为超时趟数差，full 和 timely 分别按交付与双窗结算，newlate 是新增上车超限客单数。joint6.csv 按回放汇总，增收判定阈值 1e-6 元。此处只统计已有路径，没有改写原调度程序或新增交通复制。各表不作多重比较调整。

revise.py、render.py、qa.py、compare.py、pack.py 为论文工作区排版和归档辅助工具，依赖工作区内的历史 Word、PDF、字体及本地软件。归档以实验复算为目的，不包含历版 Word。qa.log 记录核验稿和原版摘要。旧目录中的历史程序仅作来源记录。复现本轮只需上面四个命令。
