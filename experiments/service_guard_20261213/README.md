# 第五章复算说明

在空目录解压后运行下列命令。请用副本，脚本会在该目录重写本轮结果。保留原压缩包。实验记录与程序仅供课题组内核验。

```sh
P=experiments/service_guard_20261213
python3 -B "$P/replay.py"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B "$P/guard.py"
python3 -B "$P/check.py"
python3 -B "$P/independent.py"
LC_ALL=C shasum -a 256 -c SHA256SUMS
```

版本见 versions.txt。若机器不同，先核对数值与事件序列，压缩字节和最后几位浮点数可能随平台变化。结果归档不依赖远程服务。revise.py、render.py、qa.py、pack.py 用于原工作区制稿与归档，需历史文稿、字体和排版软件，不在实验复算步骤内。

## 试验层次

- 表 5-3a 读取 ch5_20261210 下 32 份 fixed 日志中的 96 条主轨迹。另核对 ch5_stability_20261211 内 160 份 synthetic 日志中的 640 条重复轨迹。rep 为 0 表示原主试验，1 至 5 对应五次重复。两个协议分别比较，不跨协议相减。
- runs.csv 按场景和路线规则，trips.csv 按车次，orders.csv 按订单。场景、车辆从零编号，订单从 1 编号。dyn 表示开场后发布，active 表示途中接纳，startP 表示出发前已接客单，opening 在货单表中指所属车次于开场发车。joint、separate、freight 为同行、同趟分段、纯货车次。里程按车辆计，mixed 是至少一客一货同时在车时的行驶里程。independent.py 从装卸时间区间和逐段行驶时间复核里程与类别。单笔货单一次同行即计一次，同行里程不按货单数加权。
- 表 5-12 单独用 dynamic_equal_epoch_budget_20261127/cases.pt 和种子 27112732 加场景号生成的发布流程，按订单类别约半数开场，实际发布生成器另加 7731。原始样本摘要及 SHA256 见 protocol.json。开场不计试插次数，随后每轮各车共用 1 500 次上限，沿用 model_audit_20261212/controlled.py 的逐车次序和达到计数上限后舍弃候选的规则。无墙钟截止，4 个进程分别处理完整场景，均为单线程 PyTorch。只修改候选过滤条件，未更改旧程序。
- guard_runs.csv 和 raw 记录每个场景的两种路线规则与三档约束。level 1 限上车延后，2 另限在途增加，3 再限提前。均为 5 分钟，时间容差 0.006 分钟。passengers.csv 逐客单记录首次预计上车 pickup、首次预计在途 ride、上车偏移 shift 和额外在途 extra。这里 opening 指开场时已确认的客单。dynOK 为达标动态货量，allOK 为全天达标货量。各档均保留预约窗及原个人硬上限。以首次接单记录为参照，不假定平台已经向乘客承诺到达时刻。
- check.py 复核所有线路及乘客时刻，第一档与 extra_events 中的 Trial 文件逐事件、逐承诺、逐轮比对。ci.csv 对 32 个场景进行 20 000 次配对重采样，种子 26121305。D1-SP 指保序减锁定，D2-SP 指重排减保序。D2-D1-j 指第 j 档两种规则之差，interaction-j 指第 j 档的规则差减第一档的规则差。repeated 对每个场景先平均五次，再重采样。区间为未校正多重比较的 95% 百分位区间。
