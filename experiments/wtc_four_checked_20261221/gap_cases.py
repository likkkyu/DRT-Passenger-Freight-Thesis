"""Offline comparison of the actual N25 assignments and concurrent loads."""
from gap_check import DEST, OUT
from protocol import config, dataset, read, record_path, replay, encode


def describe(sample,seq,profile):
    a=replay(sample,seq,25,profile)
    trips=[]
    route=[]
    active=set()
    high=0
    for v in seq:
        if v==51:
            continue
        if not v:
            assert not active
            trips.append(route)
            route=[]
        else:
            route.append(v)
            if v<=25:
                active.add(v)
            else:
                active.remove(v-25)
            high=max(high,len(active))
    assert high<=6 and len(trips)==a['trips']
    return dict(t=trips,h=high,s=a['total'],p=a['passenger'],c=a['cargo'],o=a['ontime'],
                d=round(a['km'],1),u=sorted(set(range(1,26))-set(seq)))


def main():
    data=[]
    p=config(25)['profile']
    diag=read(OUT/'tail_witness_25.json')
    for row in dataset(25)[:-1]:
        i=row['i']
        s=row['sample']
        def load(m,r=0):
            rec=read(record_path(DEST,25,i,m,r))
            assert rec['scenario']==row['scenario']
            return rec
        sets=[load('DRL')['actions'],load('GA')['initial_actions']]
        sets.extend(load(m,r)['actions'] for r in range(5) for m in ('GA','SA'))
        plans=[describe(s,seq,p) for seq in sets]
        assert set(plans[0]['u'])==set(diag[i]['missed'])
        data.append(dict(plans=plans,passenger=s['node_type'][:25]))
    page=HTML.replace('DATA_HERE',encode(data))
    (OUT/'25单逐例对照.html').write_text(page,encoding='utf-8')


HTML="""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>25 单实验 · 逐例对照</title>
<style>
*{box-sizing:border-box}body{background:#f4f6f8;color:#162d43;margin:0;font:15px/1.55 system-ui,"PingFang SC",sans-serif}
main{max-width:1080px;margin:auto;padding:30px 18px}h1{margin:6px 0 12px;font-size:29px}p{margin:9px 0;color:#496178}
nav,.legend,header,.row{display:flex;flex-wrap:wrap;align-items:center;gap:9px}
nav{margin:18px 0}select,button{background:white;color:inherit;border:1px solid #b9cbd5;padding:6px 10px;border-radius:7px;font:inherit;cursor:pointer}
button:hover,select:hover{border-color:#006f79}button:disabled{opacity:.45}section{padding:16px 18px;border:1px solid #dee6ed;border-radius:12px;background:white}
#cards{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin:15px 0}
header{justify-content:space-between}h2{font-size:19px;margin:0}strong{font-size:23px}small{font-size:13px;color:#51657c}
.row{margin:8px 0;gap:5px}.label{font-size:13px;color:#4b6275;min-width:61px}
.tag{display:inline-block;text-align:center;min-width:29px;padding:2px 4px;border-radius:5px;background:#dfedff;color:#1a4f85;font-weight:600;font-variant-numeric:tabular-nums}
.freight{background:#d7f1e9;color:#006558}.mark{box-shadow:inset 0 0 0 2px #d6580b}
.rule{background:#123b52;color:#fff;border-radius:9px;padding:13px 15px;margin:14px 0}
.foot{margin-top:13px;border-top:1px solid #e3eaf0;padding-top:8px;color:#556e7d;font-size:13px}
@media(max-width:820px){#cards{grid-template-columns:1fr}main{padding:18px 10px}h1{font-size:24px}}
</style><main>
<small>静态客货共享实验　/　25 单　/　200 个配对场景</small>
<h1>同一批订单，怎么分到不同车次？</h1>
<p>每趟至少完成 4 单，最多出 5 趟。每辆车同时在途的订单不得超过 6 单，送完后可以再接新单。</p>
<nav><button id="prev">上一例</button><select id="case" aria-label="场景"></select><button id="next">下一例</button>
<select id="seed" aria-label="重复序号"></select><select id="mode" aria-label="展示内容"><option>按取单顺序分组</option><option>显示完整取送顺序</option></select></nav>
<div class="legend"><span class="tag">客</span>客单　<span class="tag freight">货</span>货单　<span class="tag mark">7</span>橙框标出 DRL 未完成的订单　<span id="legend"></span></div>
<div id="why" class="rule"></div><div id="cards"></div>
<p>序号从 1 开始，原始记录下标从 0 开始。蓝绿数字是本场景内的订单编号。共同初解按取点窗末排序后成对插入，未运行 GA 或 SA 搜索。每次只展示指定的一次重复，正式统计使用全部五次的平均值。完成单数包含迟到但合规送达的货单。</p>
</main><script>
const data=DATA_HERE;
const get=id=>document.getElementById(id), pick=get('case'),seed=get('seed'),mode=get('mode');
data.forEach((d,i)=>pick.add(new Option('第 '+(i+1)+' 例 · DRL 完成 '+d.plans[0].s+' 单',i)));
for(let i=0;i<5;i++)seed.add(new Option('GA、SA 第 '+(i+1)+' 次',i));
function show(){
const i=pick.selectedIndex,j=seed.selectedIndex*2,d=data[i],a=d.plans[0],detail=mode.selectedIndex===1;
get('prev').disabled=i===0;get('next').disabled=i===199;
get('legend').textContent=detail?'＋ 取单　− 送达':'';
get('why').textContent='原始下标 '+i+'　·　DRL 用了 '+a.t.length+' 趟。'+(!a.u.length?'全部送达。':a.u.length<4?'最后剩 '+a.u.length+' 单，不足 4 单。'+(a.t.length===5?'车次也已用完。':'还有车次额度，也无法单独发车。'):'最后剩 '+a.u.length+' 单。保留已有车次时，余单无法组成一趟合规的新车次。');
function tag(v,full){const k=(v-1)%25+1;return '<span class="tag '+(d.passenger[k-1]?'':'freight ')+(a.u.includes(k)?'mark':'')+'">'+(full?(v>25?'−':'+'):'')+k+'</span>'}
get('cards').innerHTML=[0,1,2+j,3+j].map((idx,k)=>{
const p=d.plans[idx];return '<section><header><h2>'+['DRL 完整解码','共同插入初解','GA ＋ 成对插入','SA ＋ 成对插入'][k]+'</h2><strong>'+p.s+' / 25</strong></header>'+
'<p>客单 '+p.p+'　货单 '+p.c+'　准时 '+p.o+'　里程 '+p.d+' km</p>'+
p.t.map((trip,t)=>'<div class="row"><span class="label">第 '+(t+1)+' 趟</span>'+trip.filter(v=>detail||v<=25).map(v=>tag(v,detail)).join('')+'</div>').join('')+
'<div class="row"><span class="label">未完成</span>'+(p.u.length?p.u.map(v=>tag(v,false)).join(''):'无')+'</div>'+
'<div class="foot">出车 '+p.t.length+' 趟　·　最多同时在途 '+p.h+' 单</div></section>';
}).join('');
}
get('prev').onclick=()=>{pick.selectedIndex--;show()};get('next').onclick=()=>{pick.selectedIndex++;show()};
pick.onchange=seed.onchange=mode.onchange=show;show();
</script></html>"""

if __name__=='__main__':
    main()
