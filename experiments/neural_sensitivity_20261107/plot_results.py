"""Full paired sensitivity figure; pointwise conditional intervals, all endpoints."""
from pathlib import Path
import csv,hashlib,json,os
P=Path(__file__).resolve().parent;ROOT=P.parents[1]


def main():
    source=P/'window_v1';a=json.loads((source/'analysis.json').read_text())
    assert a['status']=='passed' and a['all_final_plans']==672 and a['all_hard_valid']
    rows=list(csv.DictReader((source/'raw_window_plans.csv').open()));assert len(rows)==672
    cache=P/'.plot_cache';cache.mkdir(exist_ok=True);os.environ.setdefault('MPLCONFIGDIR',str(cache));os.environ.setdefault('XDG_CACHE_HOME',str(cache))
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib import pyplot as plt,font_manager
    from PIL import Image
    font=Path('/System/Library/Fonts/Supplemental/Songti.ttc')
    if font.exists():font_manager.fontManager.addfont(str(font))
    out=ROOT/'wtc2027_zh/figures/neural_sensitivity_20261107_v2';out.mkdir(parents=True,exist_ok=False)
    (out/'plot_source_snapshot.py').write_text(Path(__file__).read_text())
    methods=['learned_raw','learned_hybrid','LNS'];factors=[.5,1.,1.5];labels=['学习原始构造','学习＋短LNS','强LNS参照'];colors=['#0072B2','#7D3C98','#00735C'];markers=['o','D','^'];styles=['--','-',':']
    style={'font.family':'Songti SC','font.size':8,'axes.labelsize':8,'xtick.labelsize':7,'ytick.labelsize':7,'legend.fontsize':7,'pdf.fonttype':42,'svg.fonttype':'none','axes.unicode_minus':False,'axes.spines.top':False,'axes.spines.right':False}
    points=[]
    with plt.rc_context(style):
        fig,axes=plt.subplots(2,1,figsize=(71.5/25.4,4.2));fig.subplots_adjust(left=.22,right=.97,bottom=.11,top=.83,hspace=.4)
        for panel,(ax,key,ylabel) in enumerate(zip(axes,['service_pct','cargo_delay_fee'],['完成服务率 / %','货物迟到费用 / 单位'])):
            for method,label,color,marker,ls in zip(methods,labels,colors,markers,styles):
                s=[a['summary'][method][str(f)][key] for f in factors];mean=[v['mean'] for v in s];lo=[v['conditional_instance_CI95'][0] for v in s];hi=[v['conditional_instance_CI95'][1] for v in s]
                ax.plot(factors,mean,color=color,marker=marker,linestyle=ls,markersize=3.5,linewidth=1.,label=label)
                for x,m,l,h in zip(factors,mean,lo,hi):
                    ax.vlines(x,l,h,color=color,linewidth=.8)
                    ax.hlines([l,h],x-.018,x+.018,color=color,linewidth=.8)
                    points.append(dict(panel=key,method=method,factor=x,mean=m,conditional_CI95_low=l,conditional_CI95_high=h))
            ax.set_xticks(factors,['0.5','1.0','1.5']);ax.set_ylabel(ylabel);ax.set_xlim(.43,1.57);ax.grid(alpha=.16)
            ax.text(-.18,1.03,'(a)' if panel==0 else '(b)',transform=ax.transAxes,ha='left',va='bottom')
            if panel==0:ax.set_ylim(min(v['conditional_CI95_low'] for v in points)-.8,100.7)
            else:ax.set_ylim(bottom=-.25) # Marker padding at zero; observations remain nonnegative.
        handles,legend_labels=axes[0].get_legend_handles_labels()
        fig.legend(handles,legend_labels,loc='upper center',bbox_to_anchor=(.57,.995),frameon=False,ncol=1,borderaxespad=0,handlelength=2.1,labelspacing=.2)
        axes[1].set_xlabel('乘客取件窗口倍数')
        for ext in ['png','pdf','svg']:fig.savefig(out/f'sensitivity.{ext}',dpi=600,facecolor='white')
        plt.close(fig)
    with Image.open(out/'sensitivity.png') as im:im.convert('RGB').save(out/'sensitivity.png',dpi=(600,600))
    with (out/'points_source.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(points[0]));writer.writeheader();writer.writerows(points)
    (out/'manifest.json').write_text(json.dumps(dict(status='exported_not_yet_visually_reviewed',analysis_sha256=hashlib.sha256((source/'analysis.json').read_bytes()).hexdigest(),width_mm=71.5,dpi=600,
      caption='三种固定方法在同一32例上的乘客取件窗口响应。点为实例内先平均固定检查点后的均值，线段为95%逐点条件实例重采样区间。三个窗口离散取值，不作连续响应拟合。服务率为局部位置坐标，非柱形零基线。货物迟到费用仅针对已完成货物，须结合完成服务率解释。',
      inference='Not independent training-population intervals or real-world causal effects; fixed one-search-seed LNS reference, not an exact optimum.',exports={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()}),ensure_ascii=False,indent=2));print(out)


if __name__=='__main__':main()
