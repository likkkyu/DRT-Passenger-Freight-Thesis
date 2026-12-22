# 第四章附录 J 与同任务核算

仅用于项目内复核。输入为原有半合成试验资料，未引入新增实地调查。项目根目录下使用 Python 3.12 和 NumPy，匹配任务核查还需要原项目的 SciPy、Pandas、PyTorch。保留断言，输出路径由调用者新建，原有结果保持不变。

```sh
F=experiments/fleet_demand_20261213
O=$(mktemp -d)
python3 -B "$F/fleet/repeat.py" "$O/replay"
python3 -B "$F/fleet/validate.py" "$O/replay"
python3 -B "$F/fleet/stats.py" "$O/replay"
diff -rq "$O/replay" "$F/runs"
cp "$F/matched.py" "$O/"
ln -s "$PWD/$F/fleet" "$O/fleet"
python3 -B "$O/matched.py"
cmp "$F/matched.csv" "$O/matched.csv"
cmp "$F/matched_pax.csv" "$O/matched_pax.csv"
```

fleet 继承第四章固定车队复核包。study.py 等原文件及 fleet/results 均为旧参照。输入摘要见 fleet/source.json。repeat.py 生成本次四组 7 808 份方案，每个场景每组为两档子集各 30 份及一份全量。各场景按种子 261210 加场景号加 1000 倍重复号排序抽样，再按取件截止时刻和编号逐单试插。上车和在途限制键依次标注，999 代表不增设在途限制，末位 1 代表以仅载客最低配车数为上限。允许增加配车的单项限额方案全量与子集均逐站核对历史抽样结果。

validate.py 在分钟尺度重算 41 724 趟的逐站载荷、时间窗、乘客时间、货单达标和里程。车辆间隔为 5 分钟，按时段峰值、车辆分配和接续匹配交叉核对。全量站序与 fleet/results 对照。runs/summary.csv 中第 4 至 12 行数据为表 J-1，达标占比用全部候选作分母。changes.csv 按订单分解两档达标变化，tally.csv 汇总每轮 32 例的平均总数。intervals.csv 使用场景等权配对，先在各场景内平均，再按 261210 重采样 20 000 次。表4-4的 matched.py 在 128 个场景独立核对归档路线，未重新计时搜索。两组均按同场站、同型车辆、允许跨趟周转核算。载荷从张量还原为整人数及货量。新增的逐单记录以场景及订单号配对。

check3、check4 为项目既有离线复核脚本的控制台结果。check5 为 32 × 4 × 5 限时运行的统计重建。check6 与 six.log 分别为第六章统计和事件核验，事件重算的 runs.csv 及 ride.csv 与 dynamic_calibrated_20261212 原件字节相同。auditlog 记录交付时的表值、页码及各组实验完整性检查，组间可能共用对照，请勿相加为独立样本。此前第四章等预算试验的原计时限制见论文附录 C。
