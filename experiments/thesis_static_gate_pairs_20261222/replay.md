# 复核说明

主实验按[运行前协议](protocol.md)执行。每份模型按文件校验摘要严格载入，设置 eval、greedy，关闭参数梯度。模型和运行依赖清单见 [input/manifest.json](input/manifest.json)。样本由11月3日冻结快照生成，记录中保留取送配对。第13个只做编码器预热，未用于统计。新输入的坐标、类型、客货需求和时间窗指纹对照重建样本。旧训练机从未封存的输入无法验证。

从项目根目录运行。先在终端设定临时标签，原目录不覆盖。使用本机现有 Python 与依赖。原核验按3个后台单线程进程分配场景，独立入口也可串行复算动作。耗时受后台负载影响。硬件、解释器和依赖版本可能影响浮点数和动作，需记录任何差异。

```sh
set -e
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
dir=experiments/thesis_static_gate_pairs_20261222
task_static_gate() {
    taskpolicy -b nice -n 19 /opt/anaconda3/bin/python3 -B "$dir/$1.py" "${@:2}"
}
label=$(mktemp -d "$PWD/$dir/repro.XXXXXXXX")
task_static_gate experiment prepare "$label/input"
for i in 0 1 2
do
    task_static_gate experiment worker "$label/input" "$label/w$i" "$i"
done
task_static_gate readback "$label/input" "$label/analysis" "$label/w0" "$label/w1" "$label/w2"
task_static_gate diagnostic "$label/device"
task_static_gate explain "$label/input" "$label/mechanism" "$label/w0" "$label/w1" "$label/w2"
task_static_gate compare "$label/check" "$label/analysis" "$label/device"
task_static_gate penalty "$label/penalty" "$label/w0" "$label/w1" "$label/w2"
```

- [experiment.py](experiment.py) 使用上一轮 [limits.py](../thesis_static_departure_20261222/limits.py) 的 prune 函数，维持原始访问排序和回放认证。对当前时间即使直达也来不及取的单、即使直达也无法及时送达或返场的在途单，用必要条件提前排除分支。只在本进程临时替换搜索函数。两侧均加相同计数，查询时最多展开2000个递归状态。触顶后可能继续调用返回空的函数，visits 为包含此类调用和剪枝的总进入次数。bound 为超过2000次进入的查询数。查询、展开和调用分开，不将缩减搜索次数等同加速。
- [readback.py](readback.py) 回读动作、重新评价订单、上下车、两舱载荷、180分钟、返场、先取后送、未决、乘时及绕行，复算逐项时刻与物理量。独立参考核对后计算路线类别、同载笔数、货物单位公里、能耗与时效。拒单和迟到分列，准时货单只计交付且准时的货单。每条解都以全部输入作服务率分母。同一场景的差值通过同一索引配对抽样，区间不作多重校正。
- [explain.py](explain.py) 在首次分歧前逐步重建状态，利用已验证的共同前缀，无需对所有候选再次推理。取送更新不依赖其他动作的屏蔽，拒单对象按窗末确定。回场时避免引入连续场站计数，原路径没有连续的有效回场。只比较分歧步的动作分数与两套认证，不声称恢复了每步底层计算。
- [diagnostic.py](diagnostic.py) 另查正式200单052。用两个诊断文件逐笔复核并重建共同前缀，取两个动作在本机的对数概率。单精度及双精度指网络计算精度，状态可行性检查使用同一原始精度。重复批量仅改变编码器的批量形状。测试结果不得替换正式提交。
- [compare.py](compare.py) 使用上次32个开发场景及200单正式汇总。单独列出052整例剔除和更换诊断结果的影响，后者只用于敏感性分析，不能视作同设备正式对照。
