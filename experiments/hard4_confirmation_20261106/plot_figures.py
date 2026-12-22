"""WTC scientific figures from completed hard4 evidence only.

No old soft-four arrays, smoothing, significance stars or hidden comparators.
Fixed physical width, readable points/line styles, source CSV and vector exports.
"""
from pathlib import Path
import argparse,json,hashlib,csv,math,statistics,os

P=Path(__file__).resolve().parent;ROOT=P.parents[1];W=ROOT/'wtc2027_zh'


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
 parser=argparse.ArgumentParser();parser.add_argument('--output',default=str(W/'figures/hard4_20261106_v1'));parser.add_argument('--framework-only',action='store_true');args=parser.parse_args()
 cache=P/'.plot_cache';cache.mkdir(exist_ok=True);(cache/'xdg').mkdir(exist_ok=True)
 os.environ.setdefault('MPLCONFIGDIR',str(cache));os.environ.setdefault('XDG_CACHE_HOME',str(cache/'xdg'))
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 from matplotlib import font_manager
 from matplotlib.patches import FancyBboxPatch,FancyArrowPatch
 from PIL import Image
 output=Path(args.output).resolve();output.mkdir(parents=True,exist_ok=False);(output/'plot_source_snapshot.py').write_text(Path(__file__).read_text())
 font=Path('/System/Library/Fonts/Supplemental/Songti.ttc')
 if font.exists():font_manager.fontManager.addfont(str(font))
 style={'font.family':'Songti SC','font.size':8,'axes.labelsize':8,'xtick.labelsize':7,'ytick.labelsize':7,'legend.fontsize':7,'pdf.fonttype':42,'svg.fonttype':'none','axes.unicode_minus':False,'axes.spines.top':False,'axes.spines.right':False,'savefig.facecolor':'white','lines.linewidth':1.1}
 manifests=[];width=71.5/25.4
 def export(fig,name,alt,provenance):
  paths=[]
  for ext in ['pdf','svg','png']:
   target=output/f'{name}.{ext}';fig.savefig(target,dpi=600,facecolor='white');paths.append(target)
   if ext=='png':
    with Image.open(target) as im:rgb=im.convert('RGB');rgb.save(target,dpi=(600,600))
  with Image.open(paths[-1]) as im:metadata=dict(size_px=im.size,mode=im.mode,dpi=im.info.get('dpi'))
  manifests.append(dict(name=name,width_mm=71.5,height_mm=float(fig.get_size_inches()[1]*25.4),alt_text=alt,source=provenance,exports={str(p.relative_to(ROOT)):sha(p) for p in paths},raster=metadata));plt.close(fig)
 with plt.rc_context(style):
  fig,ax=plt.subplots(figsize=(width,3.55));fig.subplots_adjust(left=.01,right=.99,bottom=.01,top=.99);ax.set(xlim=(0,1),ylim=(0,1));ax.axis('off')
  blocks=[(.91,.105,'取送节点与订单类型\n位置、需求与时间窗'),(.745,.105,'配对偏置注意力编码器\n6层、8头、嵌入维度256'),(.575,.12,'动态状态与合法动作\n物理约束＋至少4单后缀证据'),(.405,.105,'访问节点或拒单\n联合得分与贪心选择'),(.245,.105,'执行前确定接受集与车次\n已取件请求全部送达'),(.085,.115,'独立路线回放\n逐趟至少4单、完整物理约束\n记录拒单、无残留')]
  for i,(y,h,label) in enumerate(blocks):
   box=FancyBboxPatch((.11,y-h/2),.82,h,boxstyle='round,pad=.012,rounding_size=.012',facecolor='#f1f6fa' if i<5 else '#f1f6ed',edgecolor='#273747',linewidth=.8);ax.add_patch(box);ax.text(.52,y,label,ha='center',va='center',fontsize=7.5,linespacing=1.25)
  for (y,h,_),(next_y,next_h,_) in zip(blocks,blocks[1:]):ax.add_patch(FancyArrowPatch((.52,y-h/2-.015),(.52,next_y+next_h/2+.015),arrowstyle='-|>',mutation_scale=8,color='#273747',linewidth=.8))
  ax.plot([.098,.06,.06],[.405,.405,.575],color='#555555',linewidth=.8);ax.add_patch(FancyArrowPatch((.06,.575),(.098,.575),arrowstyle='-|>',mutation_scale=7,color='#555555',linewidth=.8));ax.text(.025,.49,'更新状态',rotation=90,ha='center',va='center',fontsize=6.8)
  export(fig,'fig1_framework','取送节点经配对注意力编码；动态状态与物理掩码、至少4单后缀证据共同约束访问/拒单。离线确定车次后独立审计。',{'model_contract':str((P/'MODEL_CONTRACT.md').relative_to(ROOT)),'scope':'architecture diagram, not performance evidence'})
  if not args.framework_only:
   main_source=P/'confirmation_v1/analysis.json';study=json.loads(main_source.read_text());assert study['status']=='passed' and study['observed_final_plans']==352
   labels={'learned':'学习拒单','service_first':'规则拒单','insertion':'严格插入','LNS':'LNS','SCIP':'SCIP'}
   colors={'learned':'#0072B2','service_first':'#7D3C98','insertion':'#444444','LNS':'#B35C00','SCIP':'#00735C'};marks={'learned':'o','service_first':'D','insertion':'v','LNS':'s','SCIP':'^'}
   offsets={'learned':(-30,-17),'service_first':(23,15),'insertion':(-4,-23),'LNS':(0,-20),'SCIP':(0,-22)}
   fig,ax=plt.subplots(figsize=(width,2.6),layout='constrained');maxx=0;points=[]
   for method in labels:
    d=study['aggregates'][method];x=d['algorithm_seconds'];y=d['service_pct'];xlo,xhi=x['conditional_instance_percentile_CI95'];ylo,yhi=y['conditional_instance_percentile_CI95'];maxx=max(maxx,xhi)
    ax.errorbar(x['mean'],y['mean'],xerr=[[x['mean']-xlo],[xhi-x['mean']]],yerr=[[y['mean']-ylo],[yhi-y['mean']]],fmt=marks[method],color=colors[method],markersize=4,capsize=2,linewidth=.8)
    ax.annotate(labels[method],(x['mean'],y['mean']),textcoords='offset points',xytext=offsets[method],ha='center',va='center',fontsize=7,arrowprops=dict(arrowstyle='-',linewidth=.5,color=colors[method]))
    points.append(dict(method=method,algorithm_seconds=x['mean'],algorithm_seconds_CI_low=xlo,algorithm_seconds_CI_high=xhi,service_pct=y['mean'],service_CI_low=ylo,service_CI_high=yhi))
   lower=min(85,math.floor(min(p['service_CI_low'] for p in points)-1));ax.set(xlabel='算法时间 / s',ylabel='完成服务率 / %',ylim=(lower,101),xlim=(0,math.ceil(maxx+1)));ax.grid(alpha=.18)
   export(fig,'fig2_comparison','五种方法的服务覆盖与单线程算法耗时散点图，水平和垂直线段为32个共同实例的95%条件重采样区间。包括全部主对照，不绘制最优性暗示。',{'analysis':str(main_source.relative_to(ROOT)),'analysis_sha256':sha(main_source),'intervals':'paired instance bootstrap, conditional fixed models, not training-population intervals','scale':'scatter positional y-axis includes every CI; no bars or axis break'})
   with (output/'comparison_source.csv').open('w') as f:writer=csv.DictWriter(f,fieldnames=list(points[0]));writer.writeheader();writer.writerows(points)
   sens_source=ROOT/'experiments/hard4_sensitivity_20261106/window_v1/analysis.json';sens=json.loads(sens_source.read_text());assert sens['status']=='passed' and sens['neural_final_plans']==288
   rawfile=sens_source.parent/'raw_window_plans.csv';raw=list(csv.DictReader(rawfile.open()));factors=[.5,1.,1.5]
   fig,axes=plt.subplots(2,1,figsize=(width,3.65),layout='constrained')
   for ax,key,ylabel in zip(axes,['service_pct','objective'],['完成服务率 / %','优化目标 J（对数刻度）']):
    for seed,ls in zip([1234,4321,8765],['--',':','-.']):
     vals=[statistics.mean(float(r[key]) for r in raw if r['method']=='learned' and int(r['repeat_seed'])==seed and float(r['window_multiplier'])==factor) for factor in factors];ax.plot(factors,vals,color='#777777',linestyle=ls,linewidth=.7,alpha=.65)
    for field,label,color,marker in [('learned','学习拒单均值','#0072B2','o'),('LNS_fixed_seed','LNS（固定种子）','#B35C00','s')]:
     means=[sens[field][str(f)][key]['mean'] for f in factors];limits=[sens[field][str(f)][key]['conditional_instance_percentile_CI95'] for f in factors]
     if key=='objective':assert all(v>0 for v in means) and all(lo>0 for lo,hi in limits)
     ax.errorbar(factors,means,yerr=[[v-lo for v,(lo,hi) in zip(means,limits)],[hi-v for v,(lo,hi) in zip(means,limits)]],label=label,color=color,marker=marker,markersize=3.5,capsize=2)
    ax.set(ylabel=ylabel,xticks=factors,xlim=(.4,1.6));ax.grid(alpha=.18)
    if key=='service_pct':
     lower=min(75,math.floor(min(sens[field][str(f)][key]['conditional_instance_percentile_CI95'][0] for field in ['learned','LNS_fixed_seed'] for f in factors)-2));ax.set_ylim(max(0,lower),101);ax.legend(loc='lower left',frameon=False,fontsize=6.7)
    else:ax.set_yscale('log');ax.set_xlabel('乘客取件窗口倍数')
   axes[0].text(.02,.98,'(a)',transform=axes[0].transAxes,va='top',fontsize=8);axes[1].text(.02,.98,'(b)',transform=axes[1].transAxes,va='top',fontsize=8)
   export(fig,'fig3_sensitivity','同一32个基础实例在0.5、1.0、1.5倍乘客取件窗口下的服务率和J响应。蓝色为三个固定训练种子均值，灰色细线为各训练种子，棕色为LNS固定搜索种子1234；区间条件于固定策略。J为正值对数轴，未删除零或负数。',{'analysis':str(sens_source.relative_to(ROOT)),'analysis_sha256':sha(sens_source),'raw_source_sha256':sha(rawfile),'transformations':'instance mean within seed, then mean across three learned seeds; LNS one fixed seed; no smoothing','intervals':'paired common-instance percentile bootstrap,10000; conditional on fixed weights'})
 (output/'figure_manifest.json').write_text(json.dumps(dict(status='exported_pending_visual_review',matplotlib=matplotlib.__version__,script_sha256=sha(Path(__file__)),figures=manifests),ensure_ascii=False,indent=2))
 (output/'FIGURE_NOTES.md').write_text('''# 图件来源与检查

图件固定为71.5 mm单栏宽。PNG为600 DPI、RGB白底；PDF嵌入TrueType，SVG保留文字可编辑，需具备Songti SC字体。区间和统计单位在figure_manifest.json逐图注明，不能把导出成功当作科学或版式检查完成。所有主方法保留，无显著性星号、插值、平滑或生成式数据图。

规范参考：Scientific Agent Skills的scientific-visualization指导了来源记录、编码与导出检查；其流程知识不是本研究实验结果的证据。软件来源：Kassis T, Agarwal V, He Y, Patel D, Brueckner A M. Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents. arXiv:2609.00065,2026. https://doi.org/10.48550/arXiv.2609.00065 。2026-11-06核实arXiv作者、年份及当前记录。

完成后仍须在最终Word/PDF实际宽度逐页检查文字、边界、图注和表格对应。当前目录不会覆盖旧图，迭代请明确选择新输出目录。
''')
 print('Exported',len(manifests),'figures for visual review to',output)
if __name__=='__main__':main()
