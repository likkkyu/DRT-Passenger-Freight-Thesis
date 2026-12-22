# 全篇复核与服务约束实验记录

本包是原项目的增量归档，解压后保留 experiments 下的相对目录。在独立副本运行复算。原项目的六组动态实验 ZIP、静动态审计 ZIP、路网池、计划、学位论文原稿及写作对照目录属于外部依赖。包中不含原始轨迹、模型权重或签名。review.md 给出页码、表格和解释限制。

## 实验设计

沿用 dynamic_calibrated_20261212 的时间接口、六组策略和相同场景。A 为原计划，B 为预约确认前重编，1 仅载客、2 保序、3 有界重排。958 笔已接预约、171 趟、629 笔候选货单。32 个需求场景各 30 次交通复制，CV 取 0.20，交通种子为 26121100 加原场景编号，按 30 分钟时段生成共同冲击，方差占比 0.50。每轮最多 1500 次试插，车辆出场后且尚未返场才允许接货。先检查客运承诺，再要求预计返场距闭场和 180 分钟单趟时限均至少剩指定分钟数。时间容差 0.006 分钟。

主发布时间种子为 7731 加 26121200 加场景编号，另四套依次增加 1000。既有 9600 条为六组无余量和四组 10 分钟余量。rows 为 4 组 × 3 个新增档 × 32 × 30，共 11520 条。clocks 为 2 组 × 2 档 × 4 套额外发布 × 32 × 30，共 15360 条。每次调用原 verify.py 复核后保存逐次汇总。复算数据不包含本次新增的全事件轨迹，逐事件复现需重跑。

主试验按场景及其内部交通复制做 10000 次配对重采样，种子 261212，百分位区间按单项计算。留出场景的全部复制不参与选取，先按订单总数加权检验客运达标率，再按各次等权的平均收支比较。收支扣除增量公里和超时成本，不含重复支付的固定成本。time_cost.py 另测每车小时 10、20 元。增量时间是各趟从实际出场至返场的分钟合计之差。

## 复算顺序

项目根目录执行下列命令。统计使用安装 numpy、pandas、torch、matplotlib 的 Python。figures.py 使用 macOS 华文黑体，其他环境需替换为可显示中文的字体。provenance.py 按旧清单明确检查第四章的历史计时差异，详见 provenance.log。保留原计时汇总和本次重跑副本，二者不可混用。不要导入 run_factorial.py，该文件存在模块级运行和写入。

```bash
F=experiments/degree_review_20261212
python -B "$F/provenance.py"
python -B "$F/check45.py"
python -B "$F/passenger_audit.py"
python -B "$F/analysis.py"
python -B "$F/figures.py"
python -B "$F/time_cost.py"
python -B "$F/validate.py"
```

如需从头回放，使用单独项目副本，并为副本中的 rows 和 clocks 指定空输出目录。先按 dynamic_calibrated_20261212/README.md 在该目录编译 search.cpp，再从项目根目录运行 extra.py、clock.py，之后执行 analysis.py 至 validate.py。脚本复用已有分片，只运行缺少的文件。旧 CSV 的 cv=0 记录不计入本次 38 个单元。只做统计复核时，包内给出了基础 runs.csv 与新分片，不必重新仿真。

book.py 使用 python-docx 读取原始六组实验稿和独立建议稿，写入 /tmp/degreeKY12。render.py 依赖 soffice、pdftotext 和原字体。以 pdftoppm -r 86 -png 导出 page-001.png 等页面后由 qa.py 生成检查图。refs.py 依赖随包题录快照，必要时仅向 Crossref 查询 DOI。SHA256SUMS 以解压根目录为基准，不包含清单自身。inputs.sha256 为项目中部分关键依赖的本次指纹，原清单单独保留。
