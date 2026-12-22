# 隔离的每趟至少4单前置检查

用户确认：客货合计每个完整取送请求计1单，所有实际出车车次（含最后一趟）至少4单；可在最终计划执行前拒绝未接受请求，不能取消已取件请求。

本目录是推理/基线评价原型，没有修改根目录或历史snapshot，也没有重新训练权重。完整结果和限制见REVIEW.md。

## 运行顺序

1. 加载冻结源模块；
2. 安装dispatch_clock_fix_20261106/clock_patch.py；
3. 安装成本v4及completion_guard v1；
4. 安装本目录admission.py；
5. 恢复checkpoint中的learned/service_first策略、归一化及depot_noop；
6. 完整独立审计，min_dispatch违规不再忽略。

已提供入口，无需手工拼装：

```sh
python experiments/evaluation_alignment_20261103/cpu_entry.py experiments/hard4_admission_20261106/eval_admission.py --mode admission --scenario experiments/hard4_admission_20261106/followup_dev4_seed660611.pt --output new_development_run
```

输出目录必须不存在；终端逐模型、逐批显示进度，默认CPU1线程、batch4、单次六模型评价900秒有限预算。失败保留证据，不能自动忽略或用原不严格结果填补。无定时任务。新输出为开发诊断，不能替代独立正式确认。

当前根目录训练入口不会自动安装这些隔离模块。若以后决定训练，必须另建经过验证、保存新环境版本的训练入口，不要直接运行旧run_training_optimized.py并误以为使用了新规则。

## 搜索边界

每个候选最多2000个DFS节点，支持必要的混合取送。找到的完整后缀须用实际状态回放通过才可认证；未找到是uncertified，不是无可行解证明。当前验证物理参数在运行内固定，修改参数或模型评价前要clear缓存。依旧必须逐例独立审计。

## 当前状态

已完成6个基础场景及混合行测试、两组各4例的全部六检查点评价，48方案/407车次均满足全部硬约束；SA/GA各1个固定候选评分接入通过。未完成正式SA/GA搜索预算、独立确认集或公平计时比较。新增检查有明显CPU开销，不承诺GPU能解决Python搜索瓶颈。
