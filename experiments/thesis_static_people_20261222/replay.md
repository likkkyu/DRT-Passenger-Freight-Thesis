# 输入、复算与边界

输入锁定见[协议](protocol.md)和[后续分析说明](extension.md)。四档正式实验读取 [15:56 汇总输入清单](../thesis_static_reassign_20261222/full_a/inputs.json)中各机正式文件，重新检查文件、场景、动作指纹，用 stage1 的严格回放检查每笔身份、时窗、容量、返场和里程。人次与[先前统计](../thesis_static_temperature_20261222/passengers_a/persons.csv)逐条相符。32例用种子713020003的归档，另12例为261222731。每档场景独立重抽10000次，种子261222810加订单数，同一档同样本量用相同索引。区间为探索性95%百分位，不校正多重比较，不反映不同训练种子的波动。

[冻结生成器](../evaluation_alignment_20261103/snapshot/problem_mcvrptw_v2.py#L1059)先分配组别再生成组内人数。所有样本按实际人数计算，核对按80%及四舍五入生成的小组总数。人分钟用正需求量乘15取整，再乘对应客单的在车分钟。分解按人跟踪与按载荷路段积分两种实现一致。projection_delta 是固定出场、乘客顺序与上车时刻后去除货站的乘时变化，不参与实际解计分。gt5 表示该差额超过5分钟的乘客人次，不是迟到数。over25 和 over29 对应超出直达的分钟数，非绝对乘时。

重排以单趟为单位，不改变订单或车次。所有取单时刻固定，服务与行驶时间非负，取单顺序因此固定。搜索可走下一取单或已在车的任一送达，逐站守载荷、取送先后、在途上限和送达不推迟。早到取单时等到约定时刻，送达取最早可行时间。延迟送达无法改善后续时刻或已经固定的取单，也不降低乘时。用直达下界、既有返场及已有里程能耗上限剪枝。里程只用当前值加直返下界，能耗只用当前值加空车直返下界。保留没有改善的原解，计算时只认超过10⁻⁷人分钟的下降。每趟上限30000状态，142351趟中按同场景同序列复用423次，总计141928个不同车次计算，均未触顶。纯货趟无乘时可减。对改动的结果用[独立小时制核验器](verify.py)检查全部站点、时刻、容量和分项，另选24趟4单实例按原时序检验全排列，分无改善、只在调整下车顺序时改善、两类均改善各8趟，[最小值逐一相符](tests/comparison.csv)。这不是重新组合所有班次的全局最优求解。

在本目录运行，输出目录使用新名字，依赖同级历史目录和既有原始路线。所有归档只读。时间差的正负方向见各表的 first 和 second。重排后 gains/contrast.csv 以DRL减参照。重复次数不同，比较总量须除以重复数。选择诊断以同场景和完整名单去重，未加入新运行预算。

```sh
set -e
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
people_check() { taskpolicy -b nice -n 19 /opt/anaconda3/bin/python3 -B "$@"; }
work=$(mktemp -d "$PWD/replay.XXXXXXXX")
people_check people.py "$work/formal"
people_check extra.py "$work/extra"
people_check paired.py "$work/pairs" "$work/formal" "$work/extra"
people_check stats.py "$work/results" "$work/formal" "$work/extra" "$work/pairs"
people_check order.py "$work/routes"
people_check verify.py "$work/verified" "$work/formal" "$work/routes"
people_check after.py "$work/gains" "$work/formal" "$work/routes" "$work/verified" "$work/pairs"
people_check choice.py "$work/choice" "$work/formal"
people_check tests.py "$work/tests"
```
