# 固定策略敏感性评价（本地准备）

不修改正式消融代码，不启动远端任务。默认独立场景 seed=928631，区别于正式消融测试 seed=917531。

## 场景与解释

- ratio：调用原生成器改变客货比例；比例为采样概率，实际数量记录在数据中。订单类型会影响需求、距离、时间窗生成，不宣称相同订单配对。
- tw：固定基准订单，仅缩放乘客取件时间窗宽度，起点不变，截止时间截断于营业结束；货物及送达窗口不变。必须报告实际宽度，不能将边界截断后的宽度当名义倍数。
- excess：只改变额外乘车时间，固定70分钟总乘车上限；基准30分钟。评价在模型加载后、创建数据集时设置共享Config，环境和独立审计读取相同值。
- 以上是固定权重鲁棒性评价，不研究改变惩罚后的重新学习。

## 使用

在项目根目录使用有 torch 的 Python（本机 /opt/anaconda3/bin/python）：

```bash
python experiments/sensitivity_20261030/scenarios.py --output /tmp/tw075.pt --samples 500 --tw 0.75
python experiments/sensitivity_20261030/evaluate.py --scenario /tmp/tw075.pt --output-dir /tmp/sensitivity_learned1234_tw075 --checkpoint PATH_TO_TRUSTED_V3_MODEL --batch-size 16 --max-concurrent-open-orders 6 --enable-delivery-viability
python experiments/sensitivity_20261030/test_scenarios.py
```

评价复用v3策略恢复、no-op修复、原指标和独立路线审计；仅接受带v3元数据的可信自训练权重。输出目录必须不存在。审计失败保留结果并返回错误。不要加载来源不明的pt文件。

## 本地检查证据

smoke_evidence/checks.json：4个N50实例/场景；验证数据配对、时间窗宽度、客货比例、环境过期取件mask、独立审计额外乘车时间边界、场景序列化。

尚未用正式v3权重跑完整推理链。后续正式模型回收后，先在这些小样本场景验证评价入口、策略恢复和独立审计，再扩展500例。每个模型使用相同场景文件；按三个训练种子配对汇总。当前检查不证明模型效果，也不保证所有扰动场景可行。
