# 动态路线层 × 出发调度层预检结果

## Material Passport

- `material_id`: dynamic-factorial-preflight-result-20261109
- `material_type`: experiment result
- `status`: completed and independently re-audited
- `scope`: exploratory three-instance preflight; not a confirmatory thesis result
- `protocol`: `dynamic_factorial_preflight_protocol_20261109.md`
- `machine_readable_result`: `dynamic_factorial_preflight_analysis_v1.json`

四组各12行，共48行，全部通过保存产物哈希、处理组完整性、运行时源码快照和独立事件日志回放。四组`cases.pt`的SHA-256均为`970bee07f5dd99013d4edb0d6effbe3ace35b7b47eef0fe7009b1ee62cc316cf`；逐处理释放时刻和答复截止完全一致。

| 车数 | 答复窗 | D1-E | D2-E | D1-W | D2-W | D2-E−D1-E | D1-W−D1-E | 交互 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 5 | 15 | 31.33 | 33.00 | 32.33 | 34.33 | +1.67 | +1.00 | +0.33 |
| 5 | 45 | 35.00 | 35.67 | 35.00 | 36.00 | +0.67 | 0 | +0.33 |
| 6 | 15 | 36.00 | 38.00 | 37.33 | 38.33 | +2.00 | +1.33 | −1.00 |
| 6 | 45 | 40.00 | 41.00 | 40.33 | 41.00 | +1.00 | +0.33 | −0.33 |

数值为完成订单/实例，交互为`(D2-W−D1-W)−(D2-E−D1-E)`。D2在四层均值上均高于D1，但45分钟两层各存在一个D2相对D1的负例；MDW均值效应较小，交互方向随资源层改变。因此正式设计保留完整2×2分解，而不把D2和MDW包装成一个不可拆分方法。

D2的整例算法时间均值约5.07–10.29秒，D1约0.24–0.59秒；观测最大单次决策为0.452秒。MDW累计主动等待约77.6–148.1分钟/实例，这属于运营时序而非计算等待，须和完成量共同报告。

正式32例协议已在`dynamic_factorial_confirmation_protocol_20261109.md`冻结。D0-E的首个正式组完成后，D1-E曾因共同实例被全档案查重误判而在产生任何方法行前中止，见失败目录的`ABORTED.md`。后续增加了显式共同实例来源和哈希验证，在新目录完成五组正式运行；正式结果见`dynamic_factorial_confirmation_validation_20261109.md`。旧失败目录仅作执行溯源，不纳入分析。
