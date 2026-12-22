"""Scoped thesis revision. Call edit(d) on a python-docx Document before saving a NEW copy."""
from copy import deepcopy
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.table import Table
from docx.shared import Twips
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT

def edit(d):
    paras = d.paragraphs
    def locate(lead):
        matches = [p for p in paras if p.text.startswith(lead)]
        if len(matches) != 1:
            raise ValueError(f"{lead}: {len(matches)} matches")
        return matches[0]
    def replace_one(p, old, new):
        # Edit a single plain run, preserving all surrounding citation/section XML.
        matches = [r for r in p.runs if old in r.text]
        if len(matches) != 1:
            raise ValueError(f"{old}: {len(matches)} runs")
        r = matches[0]
        if r._r.xpath(".//w:fldChar|.//w:instrText|.//m:oMath"):
            raise ValueError("Unexpected inline object")
        r.text = r.text.replace(old, new)
    def change(lead, old, new):
        replace_one(locate(lead), old, new)
    def cell_change(old,new):
        matches = [p for t in d.tables for r in t.rows for c in r.cells for p in c.paragraphs if old in p.text]
        if len(matches)!=1:
            raise ValueError(f"{old}: {len(matches)} cells")
        replace_one(matches[0],old,new)
    def plain_clone(p,text):
        clone = Paragraph(deepcopy(p._p),p._parent)
        if len(clone.runs)!=1 or clone._p.xpath(".//w:sectPr|.//w:bookmarkStart|.//w:fldChar|.//m:oMath"):
            raise ValueError("Unexpected paragraph template")
        clone.runs[0].text = text
        return clone

    cell_change("另有首趟已接客单 298 笔","开场已确认客单 298 笔")
    cell_change("逐车核对首趟站序，固定发布时间和答复期限。","逐车核对开场站序与待发车辆，固定发布时间和答复期限。")
    change("多计划方法能够为同一车辆","使用当时已知的预约单构造首趟，逐车核对初始节点序列。","仅按第 0 分钟已知的预约单组批，逐车核对开场派遣的站序及尚未派出的车辆。开场后才首次出场的车辆可接纳新发布的订单。")
    change("三组分别接纳 905","预约单完成总数均为 615 笔，因此本组全天净增量与动态净增量相同。",
           "三组完成了相同的 615 笔开场预约，其中 503 笔在第 0 分钟确认，112 笔稍后确认。371 笔预约客单中，开场已确认 298 笔，另 73 笔随车辆稍后首次出场。各组预约单完成量相同，全天净增量因而等于动态净增量。")
    change("由于各组后续接纳的乘客可能不同","开场已分配的 298 笔客单","第 0 分钟已确认的 298 笔客单")
    change("表5-2　首趟已接客单","首趟已接客单","开场已确认客单")
    p=locate("有界重排下，298 笔首趟客单")
    replace_one(p,"298 笔首趟客单","298 笔开场已确认客单")
    replace_one(p,"全体首趟客单","这 298 笔客单")
    change("表中货量仅计动态货单","各场景均使用 5 辆车。车辆首次出场后，返场周转再发车的次数分别为 22、15 和 17 次。",
           "每场景使用 5 辆车。32 个场景共计 160 辆次首次出场，其中 85 辆次在第 0 分钟发车，75 辆次稍后发车。三组另有 22、15 和 17 趟由车辆返场周转后再发。")
    change("四组共用逐车首趟站序","四组共用逐车首趟站序、发布时间和答复期限。","四组的开场派遣方案、订单发布时间和答复期限相同。")
    change("四组的开场派遣方案","表5-2只跟踪共同首趟。","表5-2只跟踪开场已确认的 298 笔客单。")
    change("沿用表5-11的逐车检查顺序","各档共用首趟站序","各档共用开场派遣方案")
    change("前两项偏差均在全天已服务客单中统计","298 笔开场客单","298 笔开场已确认客单")
    change("表5-6与表6-2b见","initial 存首趟站序","initial 存各车开场站序，尚未派出的车辆为空序列")
    change("表5-7至表5-10见","按场景配对重采样 20 000 次。",
           "按场景配对重采样 20 000 次。表5-3b与第5.5.4节同行达标量见 fleet_supply_20261219/supply5.py。按场景、策略、重复编号、车辆和车次关联 trips.csv 与 orders.csv，按出场时刻区分首次与周转出车。同行达标量的配对区间沿用表5-9的种子及重采样次数。另见 fleet_chain_20261219 中的 check_ch5_transitions.py 与 check_ch5_trials.py，分别复核限时调度和固定试插次数下的动态货单履约。")

    cap=locate("表5-3a　动态货单的承运方式")
    original=cap._p.getnext()
    if original.tag!=qn("w:tbl"):
        raise ValueError("Missing Table 5-3a")
    tbl=Table(deepcopy(original),d._body)
    if len(tbl.rows)!=4 or len(tbl.columns)!=6:
        raise ValueError("Unexpected Table 5-3a layout")
    widths=[1200,850,850,930,1100,1050,902,1010,1178]
    rows=[
        ["调度规则","在途\n接入","场站\n组批","开场\n出车","稍后\n首次出车","周转\n再出车","交付\n总量","双窗\n达标","其中同行\n且达标"],
        ["整趟锁定",0,121,0,81,40,121,119,53],
        ["保序插入",68,109,14,134,29,177,174,109],
        ["有界重排",68,114,20,128,34,182,176,106],
    ]
    grid=tbl._tbl.tblGrid
    for _ in range(3):
        grid.append(deepcopy(grid[-1]))
        for row in tbl._tbl.tr_lst:
            row.append(deepcopy(row.tc_lst[-1]))
    tbl.autofit=False
    for col,w in zip(tbl.columns,widths):
        col.width=Twips(w)
    for i,row in enumerate(tbl.rows):
        for j,c in enumerate(row.cells):
            c.width=Twips(widths[j])
            c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            pp=c.paragraphs[0]
            rr=pp.runs
            for extra in rr[1:]:
                pp._p.remove(extra._r)
            rr[0].text=str(rows[i][j])
            pp.paragraph_format.keep_with_next=(i<3)
    after=locate("重排较保序多完成 5 笔动态货单")
    caption=plain_clone(cap,"表5-3b　动态货单的接纳方式、承运车次与履约结果（32 个场景合计，笔）")
    note=plain_clone(after,"表5-3b将同一批已交付动态货单分别按接纳方式和承运车次的出场时点分类。在途接入与场站组批之和、三类车次的承货量之和均等于交付总量。开场出车仅指第 0 分钟已派出的车次。保序组途中接入的 68 笔货单中，仅 14 笔由开场车次承运，53 笔由稍后首次出场的车辆承运，另 1 笔由周转车次承运。")
    explain=plain_clone(after,"由保序改为重排，在途接入的动态客单从 95 笔增至 111 笔，货单仍为 68 笔。动态货单的 5 笔净增量来自场站组批。两组与乘客同行的货量相同，但其中取送双窗达标的货单由 109 笔降至 106 笔。")
    node=after._p
    for el in [caption._p,tbl._tbl,note._p,explain._p]:
        node.addnext(el)
        node=el
    after5=locate("按场景、重复序号和订单编号匹配 1 570 条")
    msg=plain_clone(after,
        "将上车保护组五次运行的达标货单按承运方式拆分，保序与重排的分段承运量分别为 284 笔和 319 笔，纯货车次均为 20 笔。与乘客同行的动态货单虽由 541 笔增至 550 笔，其中双窗达标量却由 531 笔降至 518 笔。分段承运增加的 35 笔达标货单抵消了同行达标量的 13 笔降幅，合计净增 22 笔。按表5-9的配对方法，同行达标量平均每场景相差 −0.081 笔，95% 区间为［−0.544，0.331］笔，样本尚不足以判断重排是否改变了与乘客同行且按时交付的货量。")
    after5._p.addnext(msg._p)
    return d
