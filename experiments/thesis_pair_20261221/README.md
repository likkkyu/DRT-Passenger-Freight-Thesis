# 静态DRL四份权重的同例复评

2026-12-21 23:31（北京时间）在用户原Intel云机启动，路径 /root/autodl-tmp/thesis_pair_20261221，独立于 wtc_1221。原队列、模型、配额、预算与工作进程均未更改。新目录仅复制运行依赖和四份权重，不使用生产结果选模。没有启动新租赁或训练。

## 固定方案

- 100单参照第10轮，候选第9轮。200单参照第6轮，候选第7轮。每档各32个开发场景，种子713020003。四个模型共128次贪心解码。每对交替先后顺序，每完成一个场景换档。模型全部结束后再跑相同场景的就近与窗末优先两项规则，仅作解释参考。
- 使用 thesis_stage1_20261221 原始锁定入口的 samples、network、measure，V4惰性准入、固定成趟4单、在途6单、限17/34趟。逐例单样本贪心，未增加推理采样和限时搜索。评分 total 与 ontime 用于评估，未改变已训练网络的排序分数。每条路线由严格核验器和独立参考检查器回放。不把用时与原固定时限队列比较。
- 差值均为候选减参照。沿用第一阶段判据，客单、总完成、准时货单三者合计均不降低才具备替换资格。另看趟数、里程、迟到分钟、乘客替换和逐场景方向。按相同场景配对重抽2000次，种子713040002，区间为探索性95%边际百分位区间。不能视作独立训练种子重复实验，不能仅凭开发结果正式更换权重。
- 复评进程使用Linux SCHED_IDLE、空闲I/O优先级、PyTorch单线程。每次新解码前检查空闲核、同一物理核其他线程、内存和CPU压力，仅给复评进程设置亲和性。可用核低于2.6、内存余量低于或等于10 GiB、CPU压力avg10达到1%或无空闲同核线程组合时等待。进入一次解码后靠内核空闲调度让出算力。共用物理主机，零干扰不能由此严格证明。
- 核验云机进程须使用 run.pid、进程表、pairs/status.json 和 run.log 一并判断。不要依靠进度文件单独判断存活。程序异常停止时先核对失败轨迹，不在已有目录覆盖写入。

## 证据与重放

status_*.json 为三机原实验的只读进程、分片、记录数快照。每档200例，每例GA和SA各5次、DRL一次，记录条数与完整场景数分别统计。SCIP按独立80例计数。compare_idle.py 是独立串行复评程序，package.py 为最小源码打包器。两份样本和各 snapshot_*.tar.gz 仅含研究数据及日志，不含登录信息。项目根目录执行 python3 -B experiments/thesis_pair_20261221/audit_pairs.py 标签，读取同名快照和样本重新核验并生成新同名目录，已有目录不覆盖。--full 要求每档32个场景全部配齐。init 是单个场景的流程检查，不用于选模。

## 本轮交付

[查看判断及数字](RESULTS.md)。final 中 summary.csv 汇总各档各模型与规则，routes.csv 记录逐例指标，deltas.csv 记录配对差，audit.json 记录样本校验和与替换门槛。sharing.csv 为逐例按车次分类的承货量，sharing_totals.csv 为合计，sharing_delta.csv 为配对差。capacity_use.csv 和 capacity_totals.csv 分别记录逐例与总体里程加权货舱利用情况。models 是规则评估前封存的四份权重结果，另含逐人和逐单分解。cpu_*.json 中 pre、overlap 和 after 依次表示原任务在复评启动前已结束、跨过启动时刻、启动后开始的记录。

重新计算请复制本目录脚本、样本和快照到 experiments 下新的同级目录，保留相邻的第一阶段目录、原始模型和项目源码。进入新目录后，依次运行 python3 -B audit_pairs.py final --full、python3 -B sharing.py final、python3 -B sharing_delta.py final、python3 -B capacity_use.py final。用 models 标签同样复算四份权重数据，再运行 python3 -B inspect_trips.py 和 python3 -B passengers.py 生成逐单诊断。复核原归档时直接在本目录执行 shasum -a 256 -c SHA256SUMS 即可。

运行 python3 -B rule_check.py 可在重建的 final 目录生成 rule_check.csv，记录逐例客单替换、趟数上限和恰好4单的车次数。原始轨迹与规则配对统计均在 snapshot_final.tar.gz 中。最终归档校验采用相对路径。
