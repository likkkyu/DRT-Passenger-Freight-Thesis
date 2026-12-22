"""Current frozen-checkpoint deployment architecture; no performance data."""
from pathlib import Path
import hashlib,json,os
P=Path(__file__).resolve().parent;ROOT=P.parents[1]


def main():
    cache=P/'.plot_cache';cache.mkdir(exist_ok=True);os.environ.setdefault('MPLCONFIGDIR',str(cache));os.environ.setdefault('XDG_CACHE_HOME',str(cache))
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib import pyplot as plt,font_manager
    from matplotlib.patches import FancyBboxPatch,FancyArrowPatch
    from PIL import Image
    font=Path('/System/Library/Fonts/Supplemental/Songti.ttc')
    if font.exists():font_manager.fontManager.addfont(str(font))
    out=ROOT/'wtc2027_zh/figures/neural_framework_20261107_v2';out.mkdir(parents=True,exist_ok=False)
    (out/'plot_source_snapshot.py').write_text(Path(__file__).read_text())
    style={'font.family':'Songti SC','font.size':7.5,'pdf.fonttype':42,'svg.fonttype':'none','axes.unicode_minus':False}
    with plt.rc_context(style):
        fig,ax=plt.subplots(figsize=(71.5/25.4,3.3));fig.subplots_adjust(left=.01,right=.99,bottom=.01,top=.99);ax.set(xlim=(0,1),ylim=(0,1));ax.axis('off')
        blocks=[(.94,.075,'取送节点与订单角色\n位置、两类需求、时间窗'),(.81,.085,'配对偏置注意力编码\n6层、8头、维度256'),(.65,.10,'动态状态与候选证书\n时钟、容量、履约与每趟≥4单\nCPU float32转移核对'),(.48,.075,'贪心联合动作\n访问、未取件拒单或合法返场'),(.34,.075,'原始构造计划\n出车前确定接受集与取送路线'),(.205,.075,'可选0.5 s手工LNS\n学习与规则组共用移除—修复'),(.06,.075,'独立物理审计与费用复算\n完整履约、所有车次至少4单')]
        for i,(y,h,label) in enumerate(blocks):
            ax.add_patch(FancyBboxPatch((.11,y-h/2),.77,h,boxstyle='round,pad=.01,rounding_size=.012',facecolor='#f1f6fa' if i<5 else '#f1f6ed',edgecolor='#273747',linewidth=.8));ax.text(.495,y,label,ha='center',va='center',linespacing=1.15,fontsize=7.2)
        for (y,h,_),(z,hz,_) in zip(blocks,blocks[1:]):ax.add_patch(FancyArrowPatch((.495,y-h/2-.012),(.495,z+hz/2+.012),arrowstyle='-|>',mutation_scale=7,color='#273747',linewidth=.8))
        ax.plot([.10,.055,.055],[.48,.48,.65],color='#555555',linewidth=.8);ax.add_patch(FancyArrowPatch((.055,.65),(.10,.65),arrowstyle='-|>',mutation_scale=7,color='#555555',linewidth=.8));ax.text(.023,.565,'更新状态',rotation=90,fontsize=6.7,ha='center',va='center')
        ax.plot([.89,.94,.94],[.34,.34,.06],color='#555555',linestyle='--',linewidth=.8);ax.add_patch(FancyArrowPatch((.94,.06),(.89,.06),arrowstyle='-|>',mutation_scale=7,color='#555555',linewidth=.8));ax.text(.975,.20,'原始计划亦审计',rotation=90,fontsize=6.5,ha='center',va='center')
        for ext in ['png','pdf','svg']:fig.savefig(out/f'framework.{ext}',dpi=600,facecolor='white')
        plt.close(fig)
    with Image.open(out/'framework.png') as im:im.convert('RGB').save(out/'framework.png',dpi=(600,600))
    (out/'manifest.json').write_text(json.dumps(dict(status='exported_not_yet_visually_reviewed',width_mm=71.5,dpi=600,scope='Deployment of unchanged old weights; physical certificate and optional shared hand-LNS; no claim that training used this full guard or that learned rejection improved performance.',protocol='experiments/neural_confirmation_20261107/confirmation_v1/plan.json',exports={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in out.iterdir() if f.is_file()}),ensure_ascii=False,indent=2));print(out)


if __name__=='__main__':main()
