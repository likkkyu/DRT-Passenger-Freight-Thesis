from pathlib import Path
import json, hashlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib import font_manager
OUT=Path(__file__).resolve().parent
font_manager.fontManager.addfont('/System/Library/Fonts/Hiragino Sans GB.ttc')
plt.rcParams.update({'font.family':['Hiragino Sans GB','DejaVu Sans'],'svg.fonttype':'none','pdf.fonttype':42,'axes.unicode_minus':False})
C={'learn':('#eef5fb','#235c87'),'rule':('#f0f6f1','#326647'),'out':('#fff6e9','#895713'),'plain':('#f4f5f7','#44505c')}
def canvas(title,sub,w=16,h=10):
 f,ax=plt.subplots(figsize=(w,h));f.subplots_adjust(0,0,1,1);ax.set(xlim=(0,160),ylim=(0,100));ax.axis('off');f.patch.set_facecolor('white')
 ax.text(6,95,title,fontsize=21,weight='bold',color='#182d3d',va='center');ax.text(6,90,sub,fontsize=10,color='#526372')
 return f,ax
def box(ax,x,y,w,h,title,body='',kind='learn',fs=11):
 bg,edge=C[kind];ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.35,rounding_size=1.1',facecolor=bg,edgecolor=edge,lw=1.35))
 ax.text(x+2,y+h-3,title,fontsize=12,weight='bold',color=edge,va='top')
 if body:ax.text(x+2,y+h-8,body,fontsize=fs,color='#202d37',va='top',linespacing=1.55)
def arrow(ax,a,b,label='',dashed=False,rad=0):
 ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=13,lw=1.3,color='#586b7a',linestyle='--' if dashed else '-',connectionstyle=f'arc3,rad={rad}'))
 if label:ax.text((a[0]+b[0])/2,(a[1]+b[1])/2+1.5,label,fontsize=9,ha='center',color='#526372',bbox=dict(fc='white',ec='none',pad=1))
def route(ax,pts,dashed=False):
 for p,q in zip(pts[:-2],pts[1:-1]):ax.plot([p[0],q[0]],[p[1],q[1]],color='#586b7a',lw=1.3,ls='--' if dashed else '-')
 arrow(ax,pts[-2],pts[-1],dashed=dashed)
def footer(ax,t):ax.text(6,3,t,fontsize=9,color='#526372',va='bottom')
def save(f,name):
 for ext in ['svg','pdf','png']: f.savefig(OUT/f'{name}.{ext}',dpi=300,facecolor='white')
 plt.close(f)
f,a=canvas('技术路线｜从静态订单到可追踪的服务决策','代码核查：2026-10-28 · 本地分支 reject-split-doc-sync · 主线入口 run_training_optimized.py')
box(a,6,64,32,19,'01 场景与输入','N 个预知订单，客 / 货两类\n取送配对、时间窗、双舱容量\n车队预算 Kmax = ⌈N/6⌉','plain')
box(a,45,64,32,19,'02 订单关系编码','6 维数值 + 5 类类型嵌入\n取送配对偏置自注意力\n缓存节点表示与图上下文')
box(a,84,64,32,19,'03 自回归联合决策','节点访问得分 + 拒单得分\n约束掩码 → 动作分布\n每步更新资源与订单状态')
box(a,123,64,31,19,'04 排程与评价','输出路线及显式拒单记录\n完成 / 拒单 / 未完成\n成本分项与约束诊断','out')
for x in [38,77,116]:arrow(a,(x+0.5,74),(x+6.5,74))
box(a,84,32,32,23,'规则环境与前瞻检查','当前：容量、配对、时间\n接单：在途订单可完成性\n送达：后续合法送达路径\n返场、派遣与拒单门控','rule')
arrow(a,(100,55),(100,64),'动作可用性');arrow(a,(113,64),(113,55),dashed=True)
box(a,6,32,66,23,'训练闭环：默认单轨迹策略梯度','采样解码 → 目标 J 与轨迹 log π → 批均值基线\nL = mean[(J − stopgrad(mean J)) · log π]\nAdamW + 余弦学习率；梯度更新神经网络参数')
arrow(a,(123,65),(72,48),'训练目标',dashed=True,rad=.24)
arrow(a,(54,55),(54,64),'参数更新',dashed=True)
route(a,[(70,55),(70,59),(90,59),(90,64)],True)
box(a,6,10,148,14,'评价与贡献验证','主线测试用贪心解码；分别报告服务率、残留比例、违规幅度及耗时。\n模块消融与同预算基线用于验证各设计的贡献；代码存在某个模块不等于其效果已获验证。','out',11)
footer(a,'蓝色：可学习模块与训练　绿色：确定性约束检查　橙色：输出与验证　虚线：反馈。未运行新的训练或实验。')
save(f,'01_技术路线')
f,a=canvas('模型架构｜配对感知注意力与显式拒单解码','N 为订单数，M = 2N + 1 为车场与真实节点数；默认 d = 256，L = 6，H = 8，FFN 隐层 = 256')
box(a,5,62,34,23,'A 输入与初始表示','xᵢ = [x, y, qᵖ, qᶜ, e, l] ∈ R⁶\nhᵢ⁰ = Linear₆→₂₅₆(xᵢ) + Etype\n类型：车场、客取、客送、货取、货送\n车场单独使用二维坐标投影',fs=10)
box(a,46,62,44,23,'B 配对感知编码器 × 6','Attention = softmax(QKᵀ/√32 + bₗP)V\n残差 → BatchNorm → FFN → 残差 → BN\nP：同一订单的双向取送关系\nbₗ：每层一个可学习标量，跨头共享',fs=10)
box(a,98,62,57,23,'C 静态表示缓存','节点表示 H ∈ Rᴮ×ᴹ×²⁵⁶；图表示 = mean(H)\nWg · mean(H) → 固定上下文\nWH → glimpse K / V、logit K\n真实节点编码一次，解码过程复用',fs=11)
arrow(a,(39,74),(46,74));arrow(a,(90,74),(98,74))
box(a,5,32,43,23,'D 神经网络每步直接输入','cₜ = [h当前, 剩余客容, 剩余货容,\n        归一化时间, 剩余车队比例]\ncₜ ∈ R²⁶⁰\nqₜ = Wg · mean(H) + Ws · cₜ',fs=11)
box(a,56,32,47,23,'E 两条动作打分分支','节点分支：多头 glimpse → 指针得分\n拒单分支：Linear₂₆₀→₁(cₜ)\n拼接后：10 · tanh(logits)\n加约束掩码 → log_softmax',fs=11)
box(a,111,32,44,23,'F 输出与动作执行','每步动作数 = 2N + 2\n车场 + N 个取点 + N 个送点 + 拒单\n训练：采样；验证：贪心\n拒单对象：未开始订单中截止最早者','out',10)
arrow(a,(48,44),(56,44));arrow(a,(103,44),(111,44));arrow(a,(122,62),(88,55));arrow(a,(112,62),(36,55),dashed=True,rad=.14)
box(a,5,9,98,15,'G 完整状态与规则掩码（不直接等于神经上下文）','已访问、已取未送、取客时刻、已拒单、当前时刻、载荷、派遣数等。\n状态用于约束与前瞻检查；拒单是解码动作，不是编码器中的额外节点。','rule',11)
arrow(a,(80,24),(80,32),'掩码');arrow(a,(25,24),(25,32),'状态特征');arrow(a,(133,32),(104,17),'更新状态',dashed=True,rad=-.2)
footer(a,'P 是注意力关系偏置，不是可行性掩码。图示为训练主线默认配置；可选紧迫度偏置默认关闭。')
save(f,'02_详细模型架构')
f,a=canvas('约束机制｜当前可执行，还要保留后续完成路径','前瞻搜索只处理已接在途订单的剩余送达子问题；不等同于求解所有未接订单的全局最优路线')
box(a,6,65,39,19,'1 基础动作筛选','已访问 / 已拒单 / 取送先后\n双舱容量、硬取件窗、乘车时间\n单趟时长、营业结束及车队预算','rule',10)
box(a,59,65,42,19,'2 候选取件的承诺检查','假设接入订单 r：O′ = O ∪ {r}\n是否存在完成 O′ 并可返场的送达序列？\n不存在 → 屏蔽该取件动作','rule',10)
box(a,114,65,40,19,'3 候选送达的后续检查','执行候选送达后，剩余在途集合\n是否仍存在合法送达路径？\n默认开启 delivery viability','rule',10)
arrow(a,(45,75),(59,75));arrow(a,(101,75),(114,75))
box(a,59,34,42,23,'受限规模的组合搜索','在途订单上限：主线默认 6\n≤3：枚举；4：记忆化搜索\n更大集合：子集动态规划\n缓存距离、时间界与中间状态','rule',11)
arrow(a,(80,65),(80,57));route(a,[(133,65),(133,60),(106,60),(106,50),(101,50)],True)
box(a,6,34,39,23,'4 拒单门控','出发前 / 特定无服务动作状态\n只选择尚未开始的订单\n网络决定是否拒单，规则选对象\n拒单不推进位置、时间与载荷','rule',10)
arrow(a,(59,45),(45,45))
box(a,114,34,40,23,'5 动作选择与状态转移','掩码后的联合分布采样 / 贪心\n访问节点：更新行驶、等待和作业\n拒单：更新订单标记\n继续下一步，直至结束','learn',10)
arrow(a,(101,45),(114,45));route(a,[(25,34),(25,28),(125,28),(125,34)],True)
box(a,6,10,148,14,'终止与兜底要单独检查','解码器存在全掩码时的拒单 / 车场兜底、连续返场限制及最大步数限制；规则筛选不构成全局可行性证明。\n最终需按路线回放核对所有约束，并区分完成服务、显式拒单与未完成订单。','out',11)
footer(a,'代码锚点：state_mcvrptw_v2.py:get_mask / _has_feasible_open_completion / _get_legal_delivery_orders；attention_model.py:_get_log_p')
save(f,'03_前瞻约束机制')
files=['nets/attention_model.py','nets/graph_encoder.py','state_mcvrptw_v2.py','problem_mcvrptw_v2.py','run_training_optimized.py']
manifest={'date':'2026-10-28','branch':'reject-split-doc-sync','commit':'477897ca5fa1177930d4ca68a1acd81eda14ffeb','scope':'local code static inspection; training-entry defaults, not checkpoint verification','sources':{s:hashlib.sha256((OUT.parent/s).read_bytes()).hexdigest() for s in files},'exports':['editable SVG','vector PDF','300 dpi PNG'],'size_inches':[16,10],'font':'Hiragino Sans GB','matplotlib':matplotlib.__version__,'publisher_layout':'general manuscript/defense figures; no venue compliance claim','alt_text':'See 模型架构与创新点详解.md for detailed accessible text and source anchors.'}
(OUT/'provenance.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
print('Created 3 diagrams in SVG/PDF/PNG')
