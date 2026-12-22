# 低碳反事实实验验证记录

验证日期：2026-11-19。

## 完整性

- 正式反事实：128/128个冻结深圳道路场景完成；运行状态为`completed`。
- 路线审计：客运专用与货运专用共256个最终方案全部通过独立硬约束审计，无未解释残留和违规记录。
- 分开运营服务：121个场景完成50/50单；最低47/50单；平均49.906/50单。
- 共享运营服务：三个锁定训练种子先在场景内求均值，平均49.995/50单。
- 分析数据：`analysis_v3/instance_metrics.csv`包含128行，场景编号完整。

## 统计与图件

- 独立单元：场景。
- 配对bootstrap：10,000次，固定种子20261119。
- 主因子：广东2023年位置法电力二氧化碳因子0.4419 kg CO2/kWh。
- `analysis_v3/manifest.json`列出的15个数据、图件和报告文件均已逐项通过SHA-256复核。
- 图件均提供PNG（400 dpi）、PDF和SVG；图2使用以零为中心的发散色标，负值明确表示共享方案排放更高。

## 代码检查

- `run_counterfactual.py`、`test_counterfactual.py`和`analyze_and_plot.py`均通过Python语法编译。
- 子场景重索引单元测试通过：乘客26单、货物24单，节点、道路矩阵和取送配对维度一致。
- `git diff --check`无空白错误。

## 可复现命令

```bash
/opt/anaconda3/bin/python experiments/shenzhen_low_carbon_20261119/test_counterfactual.py

/opt/anaconda3/bin/python experiments/shenzhen_low_carbon_20261119/run_counterfactual.py \
  --lns-seconds 3 --max-minutes 35 \
  --output experiments/shenzhen_low_carbon_20261119/results_v1

/opt/anaconda3/bin/python experiments/shenzhen_low_carbon_20261119/analyze_and_plot.py \
  --counterfactual experiments/shenzhen_low_carbon_20261119/results_v1/report.json \
  --output experiments/shenzhen_low_carbon_20261119/analysis_v3
```

正式输出目录采用拒绝覆盖策略；复跑时必须使用新的版本目录，避免覆盖本次证据。
