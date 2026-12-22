# 方法文献与当前实验的对应边界（2026-11-07）

1. Kool W, van Hoof H, Welling M. Attention, Learn to Solve Routing Problems! ICLR, 2019. https://arxiv.org/pdf/1803.08475 。已访问原文第5节：区分贪心和多解搜索，披露硬件与并行差异。对本项目的启示是分列原始解码与搜索后结果，报告完整认证开销。本文没有将他们在TSP/CVRP的质量数字迁移为本项目结果，也未复现其训练。

2. Hottung A, Tierney K. Neural Large Neighborhood Search for the Capacitated Vehicle Routing Problem. ECAI 2020:443–450. DOI:10.3233/FAIA200124. https://arxiv.org/pdf/1911.09539 。已访问原文，3.3及第4节区分单实例/批搜索和学习修复算子。当前项目是旧神经方案作为初始解、后接手工LNS，不能称为该文学习修复算子的复现，也不能因为结构组合就宣称新颖。须比较同一手工搜索作用于不同初始解的贡献。

3. Thyssens D, Dernedde T, Falkner J K, Schmidt-Thieme L. Routing Arena: A Benchmark Suite for Neural Routing Solvers. arXiv:2310.04140, 2023. https://arxiv.org/abs/2310.04140 （原文PDF亦已访问）。作者提出固定时间预算与anytime评价，强调保留强传统对照。当前0.5秒是相同搜索阶段预算，**不是相同端到端预算**；10秒强LNS是质量参照，不能因搜索更久就直接宣称神经端到端更优。本项目当前未实现该文完整WRAP指标或复现其基准。

上述文献支持实验组织原则，不证明本项目的效果。新共同确认仍需保留所有种子、全部失败和负面比较结果；发表主张只能来自当前独立机器证据。
