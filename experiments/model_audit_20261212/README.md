# 静动态模型核查材料

以项目根目录为基准。压缩包仅含增量审计材料，复跑须使用原项目及其冻结场景、归档日志、权重、道路与出租车源文件。核验包不附原始轨迹、学号等正文转储或模型权重。先在项目副本保留原目录结构，避免重跑覆盖本次核验输出。运行时不要加 -O，否则 Python 会忽略断言。

## 从结论找到证据

- 表 3-2 至 3-3 见 static.log、tensor.log、boundary.log。搜索和汇总逻辑的候选修改在 review.patch。只执行 git apply --check 检查，不自动合并。
- 第四章见 factorial10.csv、spatial.csv、repeat4.log、further.log。历史代码与现工作区差异见 versions.csv 和 version_differences.diff。
- 第五章各场景总量见 verified_events.csv、control*.csv、wide*.csv、road_control.csv。contrast_budget.csv 为配对差。extra_events 记录 384 份平面、96 份道路仿真。baseline 为四份首次复跑结果的对照。
- 第六章实际承诺见 service_by_run.csv，预警见 warning.csv.gz。重编和收益见 cpp.log、insert.log、roads.log、inference.log 以及原项目的 experiments/sz_replan_20261212/README.md 及汇总表。原表的动态分层区间看 closing.log，inference.log 中 joint 为仅按场景抽样的附加对照。
- suite.log 是退出码清单，logs 内有检查输出。local.json 来自项目既有局部枚举核查器。witness.log 为现场诊断，相关案例以 local.json 为准。word.log 保存文档完整性及抽查页码。SHA256SUMS 为压缩包内文件摘要。

## 核查及补充实验

实验环境使用原项目的 Python 及 clang++，详见 environment.txt。以下命令起点为项目根目录，分组执行。最后的 closing_checks.py 还需要基稿的段落序号转储 text.txt，生成方法见下节。

```bash
set -e
cd experiments/model_audit_20261212
python audit_static.py >static.log
python audit_tensor.py >tensor.log
python boundaries.py >boundary.log
git -C ../.. apply --check experiments/model_audit_20261212/review.patch
python history_check.py >history.log
python provenance.py
python further.py >further.log
bash suite.sh >suite.log
awk '$NF != 0 {bad=1} END {exit bad || NR!=15}' suite.log
src=../../thesis_research_20261107
python "$src/verify_dynamic_local_exact_coverage.py" "$src/dynamic_local_exact_coverage_v1" --output local.json >local.log
python verifyb10.py >b10.log
python audit_dynamic.py >dynamic.log
python warning.py >warning.log
python audit_cal.py >cal.log
python rerun_cpp.py >cpp.log
python rerun_insert.py >insert.log
python verify_roads.py >roads.log
python repeat4.py >repeat4.log
python spatial.py >spatial.log
bash rerun.sh >rerun.log
python road_control.py >transfer.log
python inference.py >inference.log
python closing_checks.py >closing.log
```

## 文档

文档解释器需有 python-docx 与 Pillow。本机另用 LibreOffice、Poppler 和 macOS 字体。以下从核验目录起步。render.py 调用 revise.py 从《标定路时重编与承货实验稿》生成新文件，复跑会覆盖同名修订稿。渲染临时目录与字体配置路径在 render.py 内指定，其他系统需调整。DOC_PYTHON 可指向独立解释器。

```bash
docpython="${DOC_PYTHON:-python}"
"$docpython" - <<'PY'
from docx import Document
from pathlib import Path
d=Document(next(Path('../../deliverables').glob('学*/*标定路时重编与承货实验稿*.docx')))
Path('text.txt').write_text(''.join(f'{i} {p.text}\n' for i,p in enumerate(d.paragraphs)))
PY
mkdir -p /tmp/audit12
cp vrpfonts.conf /tmp/vrpfonts.conf
(cd ../.. && "$docpython" experiments/model_audit_20261212/render.py)
"$docpython" verify_word.py >word.log
cp /tmp/audit12/*模型核验与调度稳健性修订稿*.pdf ../../deliverables/学位论文_20261209/
```

当前项目工作区与若干历史实验的源文件不同。审计程序复算存档时使用原实验的数据约定，重做搜索时使用审计日工作区。重新训练、外部数据验证、在线标定路时接口改造不在核验包内。
