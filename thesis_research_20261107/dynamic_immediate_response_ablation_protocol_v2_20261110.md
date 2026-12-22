# 动态插单立即答复消融协议 v2

日期：2026-11-10。状态：修正后、运行前冻结。性质：复用正式32例的事后描述性消融，不属于新的确认性试验。

## 1. 与v1的唯一修正

`dynamic_immediate_response_ablation_protocol_20261110.md`中的首次D1命令在任何模拟行产生前被共同实例元数据校验终止。`--cases-file`接口仍要求命令显式给出实例数量和原始生成种子；v1漏写`--cases 32 --case-seed 98110993`。失败目录`dynamic_immediate_response_d1_v1`保留`ABORTED.md`和源码快照，不覆盖、不分析；v1的D2命令未启动。

本v2只作两项机械修正：

1. 两条命令增加`--cases 32 --case-seed 98110993`；
2. 输出目录改为`dynamic_immediate_response_d1_v2`与`dynamic_immediate_response_d2_v2`。

研究问题、实例、因素、方法、指标、区间、解释规则、停止规则和验证要求全部继承v1，不作任何结果导向修改。共同`cases.pt`的预期SHA-256仍为`a852d8b9bfbac56182654734f199f45c9c4ab5f6cad713f355a1aa1aa1f4665e`。

## 2. 修正命令

```bash
/opt/anaconda3/bin/python3 thesis_research_20261107/dynamic_pilot.py \
  --scope "Post-hoc immediate-response ablation on formal common cases; descriptive only." \
  --output thesis_research_20261107/dynamic_immediate_response_d1_v2 \
  --cases 32 --case-seed 98110993 \
  --cases-file thesis_research_20261107/dynamic_factorial_confirmation_d0_earliest_v1/cases.pt \
  --dynamic-shares 0.5 --caps 5 6 --answer-windows 15 45 \
  --policies insertion --admissions immediate --plan-pool-size 1 \
  --scheduling earliest --lead-min 60 --lead-max 150

/opt/anaconda3/bin/python3 thesis_research_20261107/dynamic_pilot.py \
  --scope "Post-hoc immediate-response ablation on formal common cases; descriptive only." \
  --output thesis_research_20261107/dynamic_immediate_response_d2_v2 \
  --cases 32 --case-seed 98110993 \
  --cases-file thesis_research_20261107/dynamic_factorial_confirmation_d0_earliest_v1/cases.pt \
  --dynamic-shares 0.5 --caps 5 6 --answer-windows 15 45 \
  --policies resequence --admissions immediate --plan-pool-size 4 \
  --scheduling earliest --lead-min 60 --lead-max 150
```

当前仍为串行CPU实验，无需GPU。
