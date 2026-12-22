# 硬约束前置检查的CPU优化

采用版本：admission_targeted.py（v3）。未采用admission_fast.py（v2精确状态缓存，命中0、无收益）。完整结果见REVIEW.md及SUMMARY.json。

## 已完成

- 单个固定候选剖析；
- 6310次目标动作位与完整mask逐次比较；
- 硬4单基础场景及混合行测试；
- 六checkpoint、同4例的24个方案动作序列/目标逐条一致；
- 同进程原版/优化版固定候选配对工程计时；
- SA/GA各8次评价的完整短搜索，候选及最终解均通过全部硬约束审计。

两个计时配对、一次模型回归不足以建立发表用的加速结论。SA/GA短搜索人口/迭代很小，不是最终调参配置，也不是神经方法优势的证据。

## 正确接入

先安装clock_patch，再安装成本v4和completion_guard，最后安装admission_targeted。每个新模型/独立搜索运行前clear其状态。原生产文件、权重和历史snapshot保持不变。

`eval_optimized.py`是回归入口，必须提供同一数据的v1 reference结果，用于强制检查动作序列一致；不是对任意新数据直接运行的正式评价入口。

```sh
python experiments/evaluation_alignment_20261103/cpu_entry.py experiments/hard4_speed_20261106/eval_optimized.py --mode admission --scenario experiments/paper_delivery_20261104/development_n50_seed614729.pt --output new_regression --reference dev4_v1
```

输出目录必须不存在。旧训练入口不会自动启用这些隔离模块，不要直接用旧入口重训并认为规则已更新。

## 关键限制

`generated_target_mask_v3.py`只为内部证据回放查询一个目标动作，其余动作位未必完成承诺核验，禁止用其整张mask直接选动作。主解码器仍计算完整可行动作集。负回答回退到完整共同函数以保留恢复逻辑。

DFS顺序及2000节点预算未变。未找到完成路径仍仅表示未认证，不能叫数学不可行。所有输出必须用独立完整审计核验，min_dispatch违规不能忽略。没有租GPU、没有启动训练、没有定时任务。
