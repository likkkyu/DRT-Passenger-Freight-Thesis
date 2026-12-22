"""Render source-grounded sensitivity summaries and paired contrasts."""
from pathlib import Path
import csv
import json
import hashlib
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
import numpy as np

HERE=Path(__file__).resolve().parent
FIG=HERE/'figures';FIG.mkdir(exist_ok=True)
font=fm.FontProperties(fname='/System/Library/Fonts/PingFang.ttc')
# Register the exact font file rather than relying on a system fallback.
fm.fontManager.addfont('/System/Library/Fonts/PingFang.ttc')
mpl.rcParams.update({'font.family':font.get_name(),'font.size':12,'axes.titlesize':14,
                    'axes.labelsize':12,'legend.fontsize':10,'axes.unicode_minus':False,
                    'axes.spines.right':False,'axes.spines.top':False,'pdf.fonttype':42,
                    'svg.fonttype':'path','savefig.facecolor':'white'})
with (HERE/'cell_summary.csv').open(encoding='utf-8-sig') as f:summary=list(csv.DictReader(f))
with (HERE/'paired_contrasts.csv').open(encoding='utf-8-sig') as f:contrasts=list(csv.DictReader(f))
SERIES=[('neural','raw','神经初解','#667780','o','--'),
        ('neural','hybrid','神经＋0.5秒LNS','#0072B2','s','-'),
        ('insertion','hybrid','严格插入＋0.5秒LNS','#B34F00','^','-.')]
manifest={}
def save(fig,name,description):
    paths=[]
    for ext in ['png','pdf','svg']:
        path=FIG/(name+'.'+ext)
        fig.savefig(path,dpi=300,facecolor='white')
        paths.append(str(path.relative_to(HERE)))
    plt.close(fig)
    manifest[name]={'description':description,'files':paths,'n_scenarios':32,
                    'estimator':'fixed-model means within scenario, then scenario aggregation',
                    'intervals':'95% paired-scenario percentile bootstrap; 100000 draws',
                    'line_meaning':'straight segments connecting evaluated parameter settings',
                    'smoothing':'none'}

def rows_for(method,phase,metric,factor):
    fixed,value=('ratio',60) if factor=='cap' else ('cap',9)
    return sorted([r for r in summary if r['method']==method and r['phase']==phase and r['metric']==metric
                   and int(r[fixed])==value],key=lambda r:int(r[factor]))

def curves(ax,metric,factor):
    for method,phase,label,color,marker,style in SERIES:
        rows=rows_for(method,phase,metric,factor)
        x=[int(r[factor]) for r in rows]
        mean=np.array([float(r['estimate']) for r in rows])
        lo=np.array([float(r['ci95_low']) for r in rows]);hi=np.array([float(r['ci95_high']) for r in rows])
        ax.errorbar(x,mean,yerr=np.vstack([mean-lo,hi-mean]),c=color,marker=marker,
                    ls=style,lw=1.9,capsize=2.8,ms=5,label=label)
    ax.set_xticks(x)
    ax.grid(axis='y',color='#DCE3E7',linewidth=.7)
    ax.set_axisbelow(True)
    ax.set_xlabel('派遣车次上限（趟）' if factor=='cap' else '乘客生成概率（%）')

fig,axes=plt.subplots(1,2,figsize=(12,4.8),layout='constrained')
for ax,factor,title in zip(axes,['cap','ratio'],['A  派遣预算响应（乘客概率60%）','B  需求构成响应（上限9趟）']):
    curves(ax,'service_rate',factor);ax.set_title(title,loc='left',pad=12)
    ax.set_ylim(65,101);ax.set_ylabel('总服务率（%）')
axes[0].legend(loc='lower right')
fig.get_layout_engine().set(rect=(0,.065,1,.935))
fig.text(.02,.018,'N50，32个配对场景；误差线为95%点态区间。每个初解追加0.5秒搜索，各管线的总耗时随构造时间变化。',fontsize=10,color='#526874')
save(fig,'01_construction_and_improvement','三条管线的总服务率随派遣预算和乘客生成概率变化，区间按32个场景配对重采样。')

fig,axes=plt.subplots(2,2,figsize=(12,7.4),layout='constrained')
for col,factor in enumerate(['cap','ratio']):
    for row,metric in enumerate(['dispatches','cap_hit']):
        ax=axes[row,col];curves(ax,metric,factor)
        ax.set_ylabel('平均实际派遣（趟）' if metric=='dispatches' else '派遣预算触顶率（%）')
        ax.set_ylim((0,13) if metric=='dispatches' else (-3,103))
        ax.set_title(f'{chr(65+row*2+col)}  '+('实际派遣量' if row==0 else '达到给定车次上限的方案比例'),loc='left')
        if row==0 and factor=='cap':
            ax.plot(range(6,13),range(6,13),':',color='#A9AFB5',lw=1.5,label='允许的派遣上限')
axes[0,0].legend(loc='lower right',fontsize=9)
fig.get_layout_engine().set(rect=(0,.075,1,.925))
fig.text(.02,.025,'上限是允许派遣的闭合路线数。触顶率按各检查点—场景方案计，神经组先在场景内平均三个固定模型。',fontsize=10,color='#526874')
save(fig,'02_dispatch_and_cap_hit','预算增加时允许派遣与实际派遣的关系，以及各档方案触顶率。两行各自使用统一纵轴。')

fig,axes=plt.subplots(1,3,figsize=(13.1,4.7),layout='constrained')
for ax,contrast,title in zip(axes,['cap_6_to_9','cap_9_to_12','ratio_30_to_90'],['A  上限6→9趟','B  上限9→12趟','C  乘客概率30%→90%']):
    ax.axvline(0,color='#77838D',lw=1,ls=':')
    limits=[0]
    for y,(method,phase,label,color,marker,_) in zip([2,1,0],SERIES):
        r=next(r for r in contrasts if r['contrast']==contrast and r['method']==method and r['phase']==phase and r['metric']=='service_rate')
        mean,lo,hi=[float(r[k]) for k in ['difference','ci95_low','ci95_high']]
        limits.extend([lo,hi])
        if r['primary_family']=='True':
            al,ah=float(r['bonferroni_low']),float(r['bonferroni_high'])
            ax.plot([al,ah],[y,y],color=color,lw=1,solid_capstyle='butt');limits.extend([al,ah])
        ax.plot([lo,hi],[y,y],color=color,lw=4,solid_capstyle='butt')
        ax.scatter(mean,y,c=color,marker=marker,s=48,zorder=4)
    low,high=min(limits),max(limits);margin=max(.18,(high-low)*.14)
    ax.set_xlim(low-margin,high+margin);ax.set_ylim(-.55,2.55)
    ax.set_yticks([2,1,0],['神经初解','神经＋短LNS','插入＋短LNS'] if ax is axes[0] else [])
    ax.set_xlabel('总服务率差（百分点）');ax.set_title(title,loc='left',pad=12)
    ax.grid(axis='x',color='#E7ECEF',linewidth=.6)
fig.get_layout_engine().set(rect=(0,.14,1,.86))
fig.text(.02,.055,'点为“后档−前档”均值差，粗线为95%配对区间；神经组合细线为3项重点比较的Bonferroni校正区间（98.33%）。',fontsize=10,color='#526874')
fig.text(.02,.018,'各面板横轴量程不同；单个场景是配对单位，三个冻结模型先在场景内汇总。其他管线为探索性95%点态区间。',fontsize=10,color='#526874')
save(fig,'03_paired_effects','三个参数变化的配对总服务率差，展示各管线95%区间及神经组合三项比较的Bonferroni区间。')
manifest['03_paired_effects']['primary_interval']='Bonferroni 98.333% marginal percentile intervals for three follow-up neural-hybrid contrasts; approximate family coverage'
(FIG/'figure_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
print('Exported three figures as PNG/PDF/SVG')
