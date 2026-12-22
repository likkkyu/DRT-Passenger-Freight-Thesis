# 重建顺序与运行记录

本目录为 2026 年 12 月 22 日的独立历史代码核查。相对路径以本目录为起点。核对封存文件用 `shasum -a 256 -c SHA256SUMS`。重建请在 experiments 下新建独立同级空目录，只复制本目录顶层 Python 脚本。保留项目 Git 历史、训练原件、论文冻结场景及相邻历史核查目录。所有输出目录均需尚不存在。使用 macOS arm64，Python 3.12.9，PyTorch 2.6.0 CPU 单精度，NumPy 1.26.4，禁用 Python 优化以保留断言。重建不需要云端登录或 GPU。下列命令按依赖顺序列出。本轮独立作业在资源允许时有时间重叠，均为低优先级、单线程。运行时间不作算法速度对照。

```sh
set -e
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
run_signal_audit() { taskpolicy -b nice -n 19 /opt/anaconda3/bin/python3 -B "$@"; }
run_signal_audit lineage.py split100 100 1 10
run_signal_audit lineage.py split200 200 1 10
run_signal_audit signal_check.py check100 100 0 7
run_signal_audit signal_check.py check200 200 0 7
run_signal_audit action_check.py act100 100
run_signal_audit action_check.py act6 200 6
run_signal_audit action_check.py act7 200 7
run_signal_audit merge_actions.py
run_signal_audit directions.py results 100 200
run_signal_audit validate.py verified
run_signal_audit terminal.py retained
run_signal_audit test_options.py -v
run_signal_audit support.py support_a
```

- [lineage.py](lineage.py) 依赖 [source.py](../thesis_static_legacy_stop_20261222/source.py)、[legacy.py](../thesis_static_legacy_stop_20261222/legacy.py) 及 [检查点列表](../static_lineage_audit_20261221/checkpoints.csv)。仅在临时目录展开 a00180e，调用前复核模型摘要与参数。split100、split200 保存输入指纹和旧代码版本，导出完整输入字段摘要并与校准核查的首轮、验证和定标重建匹配。split_a 为首次发现编号 −1 预热样本后中断的本轮检查，只保留版本和初始脚本，不参与结果。
- [signal_check.py](signal_check.py) 复用原模型与历史损失，所有参数在内存中只读，批归一化统计每次从原件重新载入。未执行优化器步。check100 和 check200 的文件 e轮号_批号.json 保存每次抽样的动作、费用、损失、梯度范数和内积矩阵。第 6 批为单例，独立于前 6 批。pilot100 为首次梯度裁剪验证失败，断言同时比较单精度展平向量范数和裁剪后的范数，未单独留存失败分项。保留初始实现。正式检查改用与参数对应的张量列表，记录展平误差并用双精度复核。early100 是第一档完成时的中间汇总。
- [action_check.py](action_check.py) 以同一输入、种子和训练模式在无梯度条件下重采样，第一次轨迹将 575 改为 500，第二次改为 620，每条都与同种子的 575 对照。保留每次拒单时的订单编号、前一站、可选站点、是否可返场和选中对数概率。act100/first_version.txt 是后来添加可选轮号参数之前的脚本。act6 和 act7 分开回放，act200 为合并记录。核验用 [严格评价器](../thesis_stage1_20261221/model.py)。异常说明为严格评价遇到的第一项失败，不能解释为该轨迹只犯一种错误。
- [directions.py](directions.py) 从内积矩阵计算各目标分项、罚值变化、同场景与跨场景基线的方向和尺度。每次抽样单独减同批均值，公式按历史损失。比较两种基线时将两次历史估计先平均，另对同样的 6 条轨迹按同场景减均值。均在裁剪前比较，不代表分两次执行优化器与一次同时处理 6 条轨迹等价。两轨迹留一基线在裁剪前恰是同场景均值基线梯度的两倍。用 0 表示没有方向的范数，方向字段留空。
- [validate.py](validate.py) 校验版本、当前存档中正式场景编号和输入哈希、样本分组、动作对账与优化器步数。[terminal.py](terminal.py) 为事后清单检查，原动作及未决结果保持不动。[support.py](support.py) 仅从上轮已验收方案读取指标，在这些终局上测试损失函数，不做策略训练。各次耗时、内存、缓存与机器状态有关。
