# 动态路线层 × 出发调度层 2×2 预检协议

## Material Passport

- `material_id`: dynamic-factorial-preflight-20261109
- `material_type`: code experiment plan
- `status`: frozen before execution
- `scope`: exploratory preflight; not a confirmatory thesis result
- `working_directory`: project repository root
- `execution`: serial CPU
- `external_upload`: none

## 研究目的

当前实现把在线方法分成两个正交层次：路线邻域决定尚未执行后缀如何改变，出发调度决定车辆何时真正离开当前节点。预检用于判断正式实验是否需要完整保留二者的析因设计，并估计计算量；不用于检验总体显著性。

## 因素与处理组

| 代码 | 路线层 | 调度层 | 计划池 |
| --- | --- | --- | ---: |
| D1-E | 保序成对插入 `insertion` | 最早出发 `earliest` | 1 |
| D2-E | 一对旧未取订单有限重排 `resequence` | 最早出发 `earliest` | 4 |
| D1-W | 保序成对插入 `insertion` | modified dynamic wait `mdw` | 1 |
| D2-W | 一对旧未取订单有限重排 `resequence` | modified dynamic wait `mdw` | 4 |

D2 的池 4 来自此前独立校准；D1 保持池 1，避免把多计划效应混入路线邻域差异。D3 截止跨车重分配不进入主析因预检，只保留为后续条件性扩展。

## 冻结实例与共同条件

- N=50，共 3 个新实例，场景种子 `94110971`。
- 动态订单比例 50%；动态提前量均匀映射为 60–150 分钟，并由取件最迟时刻截断。
- 实体车上限 5、6；答复窗口 15、45 分钟；接单控制 `hold_50`。
- 每趟最终客货合计至少完成 4 单；已取订单由原具名车辆送达。
- 已执行路段和实际离站后正在执行的下一操作冻结；等待期间尚未离站则允许重算下一操作。
- 返场周转 5 分钟，最多 9 辆具名车辆状态槽；其余物理参数沿用 `C`。
- 四组必须具有相同 `cases.pt` 哈希、逐实例物理指纹、释放时刻和答复截止。
- 每组输出协议、事件日志、汇总、输入哈希和运行时源码快照；随后由 `verify_dynamic_pilot.py` 独立回放。

## 冻结对比

以每实例完成订单数为首要响应，客运/货运完成数、趟数、主动等待、回答时延和算法时间为解释性响应。

1. earliest 下的路线效应：D2-E − D1-E。
2. MDW 下的路线效应：D2-W − D1-W。
3. D1 下的调度效应：D1-W − D1-E。
4. D2 下的调度效应：D2-W − D2-E。
5. 交互：`(D2-W − D1-W) − (D2-E − D1-E)`。

按车队上限和答复窗口分层保存实例级配对差，并给出胜/平/负。3 例只报告原始差值和描述统计，不报告或解释显著性检验。若 D2-W 出现较大尾部计算时间，正式协议须同时冻结单次决策上限或报告尾部分位数。

## 成功标准

- 四次进程均正常退出，预期各 12 行，共 48 行。
- 48 行全部通过独立事件审计；无缺失、重复处理组。
- 四组实例哈希、物理指纹、释放时刻和截止完全一致。
- 归档源码快照逐文件通过 SHA-256 复核。
- 生成一个机器可读分析文件，保存四个对比的逐层差值、运行时间和复核结论。

## 冻结命令

四条命令除 `policy`、`plan-pool-size`、`scheduling` 和输出目录外保持一致：

```sh
python thesis_research_20261107/dynamic_pilot.py --output <output> --cases 3 --case-seed 94110971 --dynamic-shares 0.5 --caps 5 6 --answer-windows 15 45 --policies <policy> --admissions hold_50 --plan-pool-size <1-or-4> --scheduling <earliest-or-mdw> --lead-min 60 --lead-max 150
```

硬超时按单组 10 分钟设置；除硬超时外不自动终止，崩溃不自动重试。
