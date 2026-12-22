# SA/GA本地与GitHub复核

## 结论与更正

现有SA/GA不能因“订单级表示”被直接认定只能相邻取送或必须替换。新版drl_aligned按StateMCVRPPDTW动态mask重放并替换动作，最终确实产生节点级交叉取送。建议优先保留、核查和对齐现有基线；新增插入/ALNS是可选增强，不是根据目前证据必须推倒重来的要求。之前将邻接展开表示直接等同于最终输出的判断不完整，已更正。未修改原算法或历史结果。

## GitHub实时分支与本地版本

本次实时分支搜索及续页共查到3条：
- main: ea2ef63045cfb85485528062f4405f4c2b80b1d2，旧baseline实现。
- reject-split-doc-sync: 477897ca5fa1177930d4ca68a1acd81eda14ffeb。
- codex/cloud-recovery-20261031: 4068715ca671b2c443502a86a262a4f42a39377a，当前归档分支。

本地baseline_utils.py、sa_mcvrppdtw.py、ga_mcvrppdtw.py、problem_mcvrptw_v2.py、state_mcvrptw_v2.py，均与reject-split-doc-sync上述提交逐字节一致。main和归档分支根目录为较旧实现；归档分支research_snapshot_20261101中的SA/GA与本地新版blob一致。不能按分支最近提交时间判断根目录算法最新。15个远端源文件已下载并核对Git blob SHA，不依赖旧remote-tracking缓存。

## 已有严格对齐结果

|规模|GA服务率|GA实例数|SA服务率|SA实例数|SA business-clean|
|---|---:|---:|---:|---:|---:|
|25|88.320%|500|89.472%|500|100%|
|50|84.928%|500|86.836%|500|99.2%|
|100|78.824%|500|80.542%|500|98.6%|
|200|61.730%|100快速预算|70.557%|500|99.6%|

实际结果标明drl_aligned_v1、semantic_mode=drl_aligned、strict、allow_reject=true、max_open6、min_dispatch4、delivery_viability=true、fallback=false、relax_commitment=false；不是单凭默认值猜测。SA实际结果均记录scoring_mode=pax_lex；GA按返回objective_cost搜索。两者评分目标确实需要明确对齐或如实作为不同策略条件报告。

N25/N50的四个主要完整结果与GitHub reject-split-doc-sync同路径blob一致。N100/N200所查完整结果路径在该分支API返回404；GA N100 20260904、SA N200 20260827的run-record存在，数值与本地完整结果吻合。不能据404断言仓库其他归档路径不存在；本地完整结果已保留。

## 输出路线结构检查与CPU重建审计

检查所有已存strict结果：每个实例至少出现一次同时打开2个及以上订单，最大open6；所查路线未见明显车内取送先序冲突或非最后路线带单返场。由此否定“新版只生成相邻取送”的笼统判断。

另用seed99999重新生成数据，按保存节点路线重建并用独立标量审计：
- GA N50：500/500重建路线硬约束通过，残留0。
- GA N100：500/500通过，残留0。
- SA N50：500/500通过，4个实例合计27单残留，与原记录一致。
- SA N200：500/500通过，2个实例合计23单残留，与原记录一致。

所有2000例重建里程与原保存值误差均小于0.001km（最大约0.000196km），支持数据/实例映射一致。仍不是原始完整动作轨迹的全量认证：原样本hash缺失、拒单身份和时间位置缺失、车场端点依路线列表推定。不能把这次重建检查称为原动作完全逐步复现。SA N100原记录7/500个不clean，合计46单残留，本轮未做N100 SA几何回放。

## 仍成立的问题及其实际含义

1. `_build_eval_meta`仅把乘客取件、总乘车、额外乘车3个违规计数相加来定义strict硬可行。其他约束主要在状态mask中执行，不能误说其完全未实施；但还需要独立审计保证覆盖，尤其hard_feasible=100%不表示残留0。SA的实际残留就是直接例证。
2. SA实际采用pax_lex，GA按objective_cost；最新DRL又按验证business_first选择checkpoint。训练目标、搜索目标、选择规则、最终评价必须分别列明。不能只给这些方法套同一comparable标签就认定目标完全一致。
3. mask重放大量替代计划动作：N50 GA平均71.808次、SA71.142次；这说明最终解由搜索与确定性修复共同决定。应记录和分析替换率，不据此断言算法无效或给出未测的统一搜索空间优劣结论。
4. 旧SA/GA走原成本函数，未显式安装cost4/guard1。已有路线可先做统一计费诊断；完整统一方法比较应冻结评价配置并对搜索使用的目标同步处理。直接改旧报告成本不等于基线已在新目标下优化。
5. 单行service_rate兼容字段实际存完成数（例如40），summary service_rate_mean已除以规模。不能据单行字段误报服务率，本文表格使用归一化汇总。
6. N200 GA是100例快速预算，不能直接把它与500例正式预算当等预算主比较。

## 下一步建议（未执行）

不优先新增算法。先对现有SA/GA完成统一成本/完整审计的小样本预检，并独立报告残留；保留原始版本、记录最小改动。涉及是否把SA搜索目标从pax_lex改为统一objective，以及是否增加节点级邻域，应先让用户确认。没有租GPU、没有启动基线搜索或模型重训。

六模型本地CPU统一入口预检尚未通过：首个子进程因OpenMP共享内存错误SIGABRT退出，不是模型约束失败。该环境故障与本轮独立标量重建审计分开记录；重建审计在单CPU进程完成。后续需要解决进程启动环境后再继续模型预检，不将其称为已通过。

证据索引：source_comparison.json、github_source_inventory.json、github_result_inventory.json、local_result_inventory.json、saved_route_structure_review.json、reconstruction_summary.json与四份逐实例重建审计。全部为本次实际检查输出。
