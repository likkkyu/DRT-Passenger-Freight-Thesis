"""Publication figure: complete new confirmation only, every frozen arm retained."""
from pathlib import Path
import csv,hashlib,json,os
P=Path(__file__).resolve().parent;ROOT=P.parents[1]


def main():
    source=P/'confirmation_v1';analysis=json.loads((source/'analysis.json').read_text())
    assert analysis['status']=='passed' and analysis['fully_audited_plans']==480
    plan=json.loads((source/'plan.json').read_text());n=plan['samples'];assert n==32
    cache=P/'.plot_cache';cache.mkdir(exist_ok=True)
    os.environ.setdefault('MPLCONFIGDIR',str(cache));os.environ.setdefault('XDG_CACHE_HOME',str(cache))
    import numpy as np
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib import pyplot as plt,font_manager
    from PIL import Image
    font=Path('/System/Library/Fonts/Supplemental/Songti.ttc')
    if font.exists():font_manager.fontManager.addfont(str(font))
    groups={}
    for spec in plan['models']:
        rows=json.loads((source/'neural'/f"{spec['policy']}_{spec['seed']}.json").read_text())['rows']
        for phase in ['raw','hybrid']:
            values=[]
            for r in rows:
                if phase=='hybrid':r=r['hybrid'];j=r['cost']['objective'];t=r['integrated_algorithm_seconds']
                else:j=r['objective'];t=r['inference_seconds']
                values.append([r['audit']['completed']*2.,j,t])
            groups.setdefault(f"{spec['policy']}_{phase}",[]).append(values)
    for phase in ['initial','short','strong']:
        values=[]
        for i in range(n):
            r=json.loads((source/'controls'/f'instance_{i}.json').read_text())[phase]
            values.append([r['audit']['completed']*2.,r['cost']['objective'],r['algorithm_seconds'] if phase=='initial' else r['integrated_algorithm_seconds']])
        groups[f'insertion_{phase}']=[values]
    order=['learned_raw','service_first_raw','learned_hybrid','service_first_hybrid','insertion_initial','insertion_short','insertion_strong']
    labels=['学习拒单','规则拒单','学习＋短LNS','规则＋短LNS','严格插入','插入＋短LNS','插入＋强LNS']
    colors=['#0072B2','#7D3C98','#0072B2','#7D3C98','#444444','#B35C00','#00735C']
    markers=['o','D','o','D','v','s','^']
    rng=np.random.default_rng(8162049);idx=rng.integers(0,n,(10000,n));summary=[];raw=[]
    for key,label in zip(order,labels):
        v=np.mean(np.asarray(groups[key]),axis=0);mean=v.mean(axis=0);lo,hi=np.quantile(v[idx].mean(axis=1),[.025,.975],axis=0)
        summary.append(dict(method=key,label=label,mean=mean.tolist(),lo=lo.tolist(),hi=hi.tolist()))
        raw.extend(dict(method=key,instance=i,service_percent=float(x[0]),J=float(x[1]),algorithm_seconds=float(x[2])) for i,x in enumerate(v))
    output=ROOT/'wtc2027_zh/figures/neural_confirmation_20261107_v1';output.mkdir(parents=True,exist_ok=False)
    (output/'plot_source_snapshot.py').write_text(Path(__file__).read_text())
    style={'font.family':'Songti SC','font.size':8,'axes.labelsize':8,'xtick.labelsize':7,'ytick.labelsize':7,'pdf.fonttype':42,'svg.fonttype':'none','axes.unicode_minus':False,'axes.spines.top':False,'axes.spines.right':False}
    with plt.rc_context(style):
        fig,axes=plt.subplots(2,1,figsize=(71.5/25.4,4.6));fig.subplots_adjust(left=.34,right=.97,bottom=.09,top=.98,hspace=.35)
        for ax,column,xlabel,panel in zip(axes,[0,2],['完成服务率 / %','完整算法耗时 / s'],['(a)','(b)']):
            for y,(s,color,marker) in enumerate(zip(summary,colors,markers)):
                ax.plot([s['lo'][column],s['hi'][column]],[y,y],color=color,linewidth=1)
                ax.scatter(s['mean'][column],y,color=color,marker=marker,s=16,zorder=3)
            ax.set_yticks(range(7),labels);ax.invert_yaxis();ax.set_xlabel(xlabel);ax.grid(axis='x',alpha=.18)
            ax.text(.02,.96,panel,transform=ax.transAxes,ha='left',va='top')
            if column==0:ax.set_xlim(min(s['lo'][column] for s in summary)-.8,100.3)
            else:ax.set_xlim(0,max(s['hi'][column] for s in summary)*1.05)
        for ext in ['png','pdf','svg']:
            fig.savefig(output/f'comparison.{ext}',dpi=600,facecolor='white')
        plt.close(fig)
    png=output/'comparison.png'
    with Image.open(png) as im:im.convert('RGB').save(png,dpi=(600,600))
    with (output/'source_data.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(raw[0]));writer.writeheader();writer.writerows(raw)
    (output/'points_and_intervals.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    manifest=dict(status='exported_not_yet_visually_reviewed',analysis_sha256=hashlib.sha256((source/'analysis.json').read_bytes()).hexdigest(),width_mm=71.5,dpi=600,
      intervals='95% paired-instance percentile bootstrap conditional on fixed checkpoints, n=32. Neural means first average three checkpoint seeds within instance.',
      plot_scope='All seven frozen arms, new common data only. Service uses a restricted positional axis, no bars or implied zero baseline. Actual integrated time, short/strong search budgets differ and are declared.',
      excluded='No SCIP result from different common data; no artificial optimality gap; no significance stars.',exports={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in output.iterdir() if f.is_file()})
    (output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2));print(output)


if __name__=='__main__':main()
