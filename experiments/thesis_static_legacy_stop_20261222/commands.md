# 核查入口与执行参数

按依赖整理，原执行有低优先级并行作业。下列每行脚本名前使用 `taskpolicy -b nice -n 19 /opt/anaconda3/bin/python3 -B`，工作目录为本目录。仅在同一项目 experiments 下使用全新同级复核目录、复制本目录脚本后依序重建，不要覆盖已封存结果。依赖本项目的 Git 历史、旧权重、static_lineage_audit_20261221 归档、reject_ablation_20261029 与 thesis_stage1_20261221。版本指纹、数据与设置分开记录。回放顺序按种子1234生成前若干个，前18例与500例逐个对齐，训练首轮种子2234。

```text
calibrate.py cal200 a00180e 200
calibrate.py cal100 a00180e 100
linear.py linear100
legacy.py pilot a00180e 200 6 0 3 event
legacy.py n200e6 a00180e 200 6 3 15 event
legacy.py n200e7 a00180e 200 7 0 18 event
legacy.py n100e10 a00180e 100 10 0 18 event
legacy.py n100e9 a00180e 100 9 0 18 event
legacy.py jul13n200e7 6af5ca0 200 7 0 3 raw
legacy.py jul13n200e6 6af5ca0 200 6 0 3 raw
legacy.py jul13n100e9 6af5ca0 100 9 0 3 raw
legacy.py jul13n100e10 6af5ca0 100 10 0 3 raw
extract.py primary a00180e
extract.py alternate 6af5ca0
audit.py results
insertions.py focus 1
insertions.py insert
protect.py stable
witness.py mask_a a00180e
witness.py mask_b 6af5ca0
goods.py goods_b
same_time.py all_goods
counter.py partial
test_legacy.py -v
```

legacy.py 的 event 对各模型首批及有可选动作却在场站空转的批次独立禁空转重放。先导运行时仅按事件触发，首批触发且已重放。raw 不追加干预。日志行号、样本编号和动作位置字段从0开始，取送节点编号从1开始，场站为0，拒单动作编号为2n+1。显式拒单对应的 rej 下标从0开始。

独立回放只按保留的完整行程计算物理指标。结果中的 retained 是按最低成趟过滤的计数，须同时检查 after，失败行不能当作合格成绩。partial 的 changed 指指定动作中与当步原策略首选不同的次数，后面自然分叉的动作不计。
