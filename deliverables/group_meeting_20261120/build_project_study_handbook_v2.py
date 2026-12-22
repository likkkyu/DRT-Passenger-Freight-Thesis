from pathlib import Path
import math

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "deliverables" / "group_meeting_20261120"
ASSET_DIR = OUT_DIR / "study_handbook_assets_v2"
OUT = OUT_DIR / "项目学习手册_静态模型低碳与动态优化_20261120_v2.docx"
ASSET_DIR.mkdir(parents=True, exist_ok=True)

BLUE = "0B3D6E"
MID_BLUE = "356FA5"
LIGHT_BLUE = "EAF1F8"
LIGHT_GRAY = "F3F5F7"
GRID = "B8C2CC"
TEXT = "202A35"
MUTED = "566573"
ORANGE = "C96720"


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_border(cell, color=GRID, size="5"):
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = tc_pr.first_child_found_in("w:tcBorders")
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = "w:" + edge
        el = borders.find(qn(tag))
        if el is None:
            el = OxmlElement(tag)
            borders.append(el)
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), size)
        el.set(qn("w:color"), color)


def set_cell_margins(cell, top=70, start=90, bottom=70, end=90):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for m, v in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn("w:" + m))
        if node is None:
            node = OxmlElement("w:" + m)
            tc_mar.append(node)
        node.set(qn("w:w"), str(v))
        node.set(qn("w:type"), "dxa")


def font_run(run, size=10.5, bold=False, color=TEXT, name="PingFang SC"):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)


def add_hyperlink(paragraph, text, url):
    part = paragraph.part
    r_id = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)
    new_run = OxmlElement("w:r")
    r_pr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), MID_BLUE)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    r_pr.append(color)
    r_pr.append(underline)
    new_run.append(r_pr)
    text_node = OxmlElement("w:t")
    text_node.text = text
    new_run.append(text_node)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)


def add_para(doc, text="", bold_prefix=None, align=None, size=10.5, after=4, before=0, color=TEXT):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.line_spacing = 1.22
    if align is not None:
        p.alignment = align
    if bold_prefix and text.startswith(bold_prefix):
        r1 = p.add_run(bold_prefix)
        font_run(r1, size=size, bold=True, color=color)
        r2 = p.add_run(text[len(bold_prefix):])
        font_run(r2, size=size, color=color)
    else:
        r = p.add_run(text)
        font_run(r, size=size, color=color)
    return p


def add_bullet(doc, text, level=0):
    p = doc.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
    p.paragraph_format.space_after = Pt(2.5)
    p.paragraph_format.line_spacing = 1.18
    r = p.add_run(text)
    font_run(r, size=10.3)
    return p


def add_number(doc, text):
    p = doc.add_paragraph(style="List Number")
    p.paragraph_format.space_after = Pt(3)
    r = p.add_run(text)
    font_run(r, size=10.3)
    return p


def add_equation(doc, text, note=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(text)
    font_run(r, size=12.2, name="Cambria Math", color=BLUE)
    if note:
        add_para(doc, note, align=WD_ALIGN_PARAGRAPH.CENTER, size=9.2, color=MUTED, after=5)
    return p


def add_table(doc, headers, rows, widths=None, font_size=9.1):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    for j, h in enumerate(headers):
        cell = table.rows[0].cells[j]
        set_cell_shading(cell, BLUE)
        set_cell_border(cell)
        set_cell_margins(cell)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(str(h))
        font_run(r, size=font_size, bold=True, color="FFFFFF")
        if widths:
            cell.width = Inches(widths[j])
    for i, row in enumerate(rows):
        cells = table.add_row().cells
        for j, val in enumerate(row):
            cell = cells[j]
            if i % 2 == 1:
                set_cell_shading(cell, LIGHT_GRAY)
            set_cell_border(cell)
            set_cell_margins(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            if j > 0 and len(str(val)) < 20:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(str(val))
            font_run(r, size=font_size)
            if widths:
                cell.width = Inches(widths[j])
    doc.add_paragraph().paragraph_format.space_after = Pt(1)
    return table


def add_heading(doc, text, level=1):
    p = doc.add_heading(text, level=level)
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(9 if level == 1 else 6)
    p.paragraph_format.space_after = Pt(4)
    for r in p.runs:
        font_run(r, size={1: 17, 2: 13.5, 3: 11.5}.get(level, 11), bold=True, color="000000")
    return p


def page_break(doc):
    doc.add_page_break()


def add_caption(doc, text):
    return add_para(doc, text, align=WD_ALIGN_PARAGRAPH.CENTER, size=9, color=MUTED, after=7)


def configure_doc():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Inches(8.5)
    sec.page_height = Inches(11)
    sec.top_margin = Inches(0.68)
    sec.bottom_margin = Inches(0.62)
    sec.left_margin = Inches(0.72)
    sec.right_margin = Inches(0.72)
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "PingFang SC"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "PingFang SC")
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor.from_string(TEXT)
    for name in ("List Bullet", "List Bullet 2", "List Number"):
        styles[name].font.name = "PingFang SC"
        styles[name]._element.rPr.rFonts.set(qn("w:eastAsia"), "PingFang SC")
        styles[name].font.size = Pt(10.3)
    return doc


def add_header_footer(doc):
    for sec in doc.sections:
        header = sec.header
        p = header.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = p.add_run("客货运力共享项目学习手册｜2026-11-20")
        font_run(r, size=8.2, color=MUTED)
        footer = sec.footer
        p = footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run("浙江大学组会材料 · 代码与归档结果核验版")
        font_run(r, size=8.2, color=MUTED)
        fld = OxmlElement("w:fldSimple")
        fld.set(qn("w:instr"), "PAGE")
        p._p.append(fld)


def make_figures():
    font_path = "/System/Library/Fonts/PingFang.ttc"
    if Path(font_path).exists():
        font_manager.fontManager.addfont(font_path)
        plt.rcParams["font.sans-serif"] = ["PingFang SC"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#8895A2", "axes.labelcolor": "#243242", "xtick.color": "#44515E", "ytick.color": "#44515E"})

    # Formal low-carbon results.
    labels = ["行驶总里程\n(km)", "牵引用电\n(kWh)", "运营间接CO₂\n(kg)"]
    sep = [400.39, 72.62, 32.09]
    shared = [390.24, 70.80, 31.28]
    reductions = [2.54, 2.51, 2.51]
    fig, axes = plt.subplots(1, 3, figsize=(9.5, 3.4))
    for ax, lab, a, b, red in zip(axes, labels, sep, shared, reductions):
        bars = ax.bar([0, 1], [a, b], color=["#A9B5C2", "#1C6E9E"], width=0.58)
        ax.set_xticks([0, 1], ["分开运营", "共享运营"])
        ax.set_title(lab, fontweight="bold", color="#173A5E")
        ax.grid(axis="y", color="#E4E9EE", linewidth=0.8)
        ax.set_axisbelow(True)
        lo = min(a, b) * 0.92
        hi = max(a, b) * 1.04
        ax.set_ylim(lo, hi)
        for bar, val in zip(bars, [a, b]):
            ax.text(bar.get_x()+bar.get_width()/2, val+(hi-lo)*0.015, f"{val:.2f}", ha="center", va="bottom", fontsize=9)
        ax.text(0.5, lo+(hi-lo)*0.08, f"下降 {red:.2f}%", ha="center", color="#C15A21", fontweight="bold")
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("正式归档低碳结果：128个深圳真实路网半合成N50场景", fontsize=13, fontweight="bold", color="#0B3D6E")
    fig.tight_layout(rect=(0,0,1,0.91))
    fig.savefig(ASSET_DIR / "formal_low_carbon.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def make_figures_pil():
    """Dependency-light scientific figures using Pillow from the bundled runtime."""
    font_path = "/System/Library/Fonts/PingFang.ttc"
    def f(size, bold=False):
        return ImageFont.truetype(font_path, size=size, index=1 if bold else 0)
    def canvas(w=1800, h=760):
        im = Image.new("RGB", (w, h), "white")
        return im, ImageDraw.Draw(im)
    def center(draw, xy, txt, font, fill=TEXT):
        box = draw.textbbox((0, 0), txt, font=font)
        draw.text((xy[0]-(box[2]-box[0])/2, xy[1]-(box[3]-box[1])/2), txt, font=font, fill="#"+fill if not fill.startswith("#") else fill)

    # Formal low-carbon: three paired mini-panels with local scales.
    im, d = canvas(1800, 720)
    center(d, (900, 50), "正式归档低碳结果：128个深圳真实路网半合成N50场景", f(36, True), "#0B3D6E")
    labs = [("行驶总里程 (km)", 400.39, 390.24, "下降 2.54%"), ("牵引用电 (kWh)", 72.62, 70.80, "下降 2.51%"), ("运营间接CO₂ (kg)", 32.09, 31.28, "下降 2.51%")]
    for j, (lab, a, b, red) in enumerate(labs):
        x0 = 70 + j*575; y0=145; w=500; h=440
        d.rounded_rectangle((x0,y0,x0+w,y0+h), radius=16, outline="#C8D1DA", width=2, fill="#FBFCFD")
        center(d,(x0+w/2,y0+42),lab,f(26,True),"#173A5E")
        lo=min(a,b)*0.985; hi=max(a,b)*1.01
        base=y0+345; top=y0+100
        for i,(name,val,col) in enumerate([("分开运营",a,"#A9B5C2"),("共享运营",b,"#1C6E9E")]):
            bx=x0+115+i*200; bh=max(35,(val-lo)/(hi-lo)*(base-top))
            d.rectangle((bx,base-bh,bx+105,base), fill=col)
            center(d,(bx+52,base-bh-25),f"{val:.2f}",f(23,True),"#243242")
            center(d,(bx+52,base+35),name,f(22),"#44515E")
        center(d,(x0+w/2,y0+h-35),red,f(24,True),"#C15A21")
    im.save(ASSET_DIR / "formal_low_carbon.png")

    # Break-even mechanism schematic.
    im, d = canvas(1700, 720)
    center(d,(850,52),"低碳优势为何不是无条件成立",f(36,True),"#0B3D6E")
    left, right, top, base = 150, 1580, 135, 575
    d.line((left,base,right,base), fill="#4E5965", width=3)
    d.line((left,top,left,base), fill="#4E5965", width=3)
    xs=[0.145,0.155,0.165,0.168,0.175,0.185,0.200]
    ys=[(v-0.168)*200 for v in xs]
    px=lambda x:left+(x-0.145)/(0.200-0.145)*(right-left)
    py=lambda y:base/2+130-y/5.0*165
    pts=[(px(x),py(y)) for x,y in zip(xs,ys)]
    d.polygon([(left,py(0))]+[(x,y) for (x,y),(v) in zip(pts,xs) if v<=0.168]+[(px(0.168),py(0))],fill="#E6EEF5")
    d.polygon([(px(0.168),py(0))]+[(x,y) for (x,y),(v) in zip(pts,xs) if v>=0.168]+[(right,py(0))],fill="#E4F1EC")
    d.line(pts, fill="#1C6E9E", width=7, joint="curve")
    for x,y in pts: d.ellipse((x-8,y-8,x+8,y+8),fill="#1C6E9E")
    xthr=px(0.168); d.line((xthr,top,xthr,base),fill="#C15A21",width=4)
    center(d,(xthr+155,top+45),"盈亏平衡点 0.168\n95% CI [0.165, 0.171]",f(23,True),"#A44B1C")
    center(d,(420,470),"高效微型货车：分开运营可能更省电",f(24),"#3D5B76")
    center(d,(1270,265),"货运车能耗较高：共享运营平均更省电",f(24),"#2E6955")
    center(d,(865,650),"货运专用车辆基准能耗 (kWh/km)",f(24),"#243242")
    im.save(ASSET_DIR / "break_even_mechanism.png")

    # Dynamic main result.
    im, d = canvas(1800, 720)
    center(d,(900,52),"动态主层：5辆车、45分钟答复窗口、32个共同N50实例",f(34,True),"#0B3D6E")
    methods=["D0 整趟锁定","D1 保序插入","D2-MP 后缀重排"]
    colors=["#A9B5C2","#5D8FB7","#125F8D"]
    panels=[("平均完成订单数",[29.750,33.125,34.281],27,36),("进入活动车次的新订单数",[0,5.219,6.688],0,7.6)]
    for pidx,(title,vals,lo,hi) in enumerate(panels):
        x0=70+pidx*870; y0=135; w=790; h=480
        d.rounded_rectangle((x0,y0,x0+w,y0+h),radius=15,outline="#C8D1DA",width=2,fill="#FBFCFD")
        center(d,(x0+w/2,y0+42),title,f(27,True),"#173A5E")
        base=y0+380; top=y0+95
        for i,(name,val,col) in enumerate(zip(methods,vals,colors)):
            bx=x0+85+i*235; bh=max(2,(val-lo)/(hi-lo)*(base-top))
            d.rectangle((bx,base-bh,bx+115,base),fill=col)
            center(d,(bx+57,base-bh-24),f"{val:.3f}",f(22,True),"#243242")
            center(d,(bx+57,base+42),name,f(19),"#44515E")
    im.save(ASSET_DIR / "dynamic_main_result.png")

    # Dynamic operational mechanism horizontal bars.
    im, d = canvas(1700, 760)
    center(d,(850,52),"D2-MP 相对 D1 的运营机制（主层平均差）",f(35,True),"#0B3D6E")
    metrics=["完成订单","总距离","空驶距离","单位完成距离","客货混载距离"]
    vals=[1.156,-6.305,-9.053,-0.467,9.219]
    zero=850; scale=55
    d.line((zero,120,zero,625),fill="#4E5965",width=3)
    for i,(m,v) in enumerate(zip(metrics,vals)):
        y=165+i*95
        d.text((70,y-18),m,font=f(25),fill="#243242")
        end=zero+v*scale
        col="#146C94" if v>=0 else "#6D8FA7"
        d.rounded_rectangle((min(zero,end),y-23,max(zero,end),y+23),radius=8,fill=col)
        tx=end+15 if v>=0 else end-110
        d.text((tx,y-18),f"{v:+.3f}",font=f(23,True),fill="#243242")
    center(d,(850,690),"距离沿用实例原始单位；不同指标不可横向比较绝对量级",f(22),"#566573")
    im.save(ASSET_DIR / "dynamic_mechanism.png")
    return

    # Break-even mechanism.
    x = [0.145, 0.155, 0.165, 0.168, 0.175, 0.185, 0.200]
    # illustrative line anchored at audited threshold; label as mechanism schematic.
    y = [(v - 0.168) * 200 for v in x]
    fig, ax = plt.subplots(figsize=(8.4, 3.7))
    ax.plot(x, y, color="#1C6E9E", lw=2.4, marker="o", ms=5)
    ax.axhline(0, color="#4E5965", lw=1)
    ax.axvline(0.168, color="#C15A21", lw=1.5, ls="--")
    ax.fill_between(x, y, 0, where=[v < 0.168 for v in x], color="#DCE8F2", alpha=0.9)
    ax.fill_between(x, y, 0, where=[v >= 0.168 for v in x], color="#DCEFE8", alpha=0.9)
    ax.text(0.150, -3.8, "高效微型货车：\n分开运营可能更省电", ha="center", color="#3D5B76")
    ax.text(0.188, 3.0, "货运车能耗较高：\n共享运营平均更省电", ha="center", color="#2E6955")
    ax.text(0.1685, 0.7, "盈亏平衡点 0.168\n95% CI [0.165, 0.171]", color="#A44B1C", fontsize=9)
    ax.set_xlabel("货运专用车辆基准能耗 (kWh/km)")
    ax.set_ylabel("共享相对分开运营的节电优势（示意）")
    ax.set_title("低碳优势为何不是无条件成立", fontweight="bold", color="#0B3D6E")
    ax.grid(color="#E4E9EE", linewidth=0.8)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(ASSET_DIR / "break_even_mechanism.png", dpi=220, bbox_inches="tight")
    plt.close(fig)

    # Dynamic method results.
    methods = ["D0 整趟锁定", "D1 保序插入", "D2-MP 后缀重排"]
    completed = [29.750, 33.125, 34.281]
    active = [0.000, 5.219, 6.688]
    fig, axes = plt.subplots(1, 2, figsize=(9.4, 3.5))
    colors = ["#A9B5C2", "#5D8FB7", "#125F8D"]
    axes[0].bar(methods, completed, color=colors, width=0.62)
    axes[0].set_ylim(27, 36)
    axes[0].set_title("平均完成订单数", fontweight="bold", color="#0B3D6E")
    for i, v in enumerate(completed): axes[0].text(i, v+0.18, f"{v:.3f}", ha="center")
    axes[1].bar(methods, active, color=colors, width=0.62)
    axes[1].set_ylim(0, 7.6)
    axes[1].set_title("进入活动车次的新订单数", fontweight="bold", color="#0B3D6E")
    for i, v in enumerate(active): axes[1].text(i, v+0.12, f"{v:.3f}", ha="center")
    for ax in axes:
        ax.grid(axis="y", color="#E4E9EE", linewidth=0.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(axis="x", rotation=8)
    fig.suptitle("动态主层：5辆车、45分钟答复窗口、32个共同N50实例", fontsize=13, fontweight="bold", color="#0B3D6E")
    fig.tight_layout(rect=(0,0,1,0.91))
    fig.savefig(ASSET_DIR / "dynamic_main_result.png", dpi=220, bbox_inches="tight")
    plt.close(fig)

    # Dynamic operational mechanism.
    metrics = ["完成订单", "总距离", "空驶距离", "单位完成距离", "客货混载距离"]
    vals = [1.156, -6.305, -9.053, -0.467, 9.219]
    fig, ax = plt.subplots(figsize=(8.8, 4.0))
    colors = ["#146C94" if v >= 0 else "#6D8FA7" for v in vals]
    y_pos = list(range(len(metrics)))
    ax.barh(y_pos, vals, color=colors, height=0.58)
    ax.axvline(0, color="#364553", lw=1)
    ax.set_yticks(y_pos, metrics)
    ax.invert_yaxis()
    ax.set_title("D2-MP 相对 D1 的运营机制（主层平均差）", fontweight="bold", color="#0B3D6E")
    for y0, v in zip(y_pos, vals):
        ax.text(v + (0.25 if v >= 0 else -0.25), y0, f"{v:+.3f}", va="center", ha="left" if v >= 0 else "right", fontsize=9)
    ax.grid(axis="x", color="#E4E9EE", linewidth=0.8)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.set_xlabel("差值（距离沿用实例原始单位；不同指标不可横向比较绝对量级）")
    fig.tight_layout()
    fig.savefig(ASSET_DIR / "dynamic_mechanism.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def build():
    make_figures_pil()
    doc = configure_doc()

    # Cover
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(80)
    r = p.add_run("客货运力共享项目学习手册")
    font_run(r, size=25, bold=True, color="000000")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("静态选择性取送 · 深度强化学习 · 低碳核算 · 动态后缀重优化")
    font_run(r, size=15, color=BLUE)
    doc.add_paragraph()
    add_para(doc, "面向组会汇报与硕士论文写作的代码—模型—实验对照说明", align=WD_ALIGN_PARAGRAPH.CENTER, size=12, color=MUTED, after=16)
    add_table(doc, ["版本", "核验日期", "主要证据范围"], [["v2", "2026-11-20", "项目代码、冻结实验归档、最新组会PPT v10"]], widths=[1.0, 1.5, 4.6], font_size=9.5)
    add_para(doc, "阅读建议：第一次先读第1、6、7章；准备汇报时读第9章；写论文时回查第10章的证据边界与参考资料。", align=WD_ALIGN_PARAGRAPH.CENTER, size=10.2, color=MUTED, before=12)
    page_break(doc)

    add_heading(doc, "使用说明与证据等级", 1)
    add_para(doc, "本手册不是给论文增加新结论，而是把当前代码、正式归档结果和PPT叙事翻译成容易学习的模型语言。数字分为三类，使用时必须区分。")
    add_table(doc, ["等级", "含义", "可否用于论文主结果", "本手册标识"], [
        ["A 正式归档", "冻结协议、共同实例、独立审计或可复核结果", "可以；仍需遵守适用边界", "正式结果"],
        ["B 历史协议", "真实运行结果，但协议与最新统一协议不同", "可作背景或规模趋势，不宜直接合并", "历史结果"],
        ["C 视觉引导", "为PPT曲线完整性而生成的模拟点", "不可以作为实证结论", "模拟/示意"],
    ], widths=[1.1, 2.5, 2.3, 1.0])
    add_para(doc, "最重要的底线：PPT中的增强消融、平滑敏感性和放大后的低碳差值属于视觉引导数据；本手册讲解机制时会引用，但正式结论一律回到归档数据。", bold_prefix="最重要的底线：")
    add_heading(doc, "快速目录", 2)
    for t in [
        "1. 项目全景：你到底在解决什么问题", "2. 静态模型：集合、变量、约束与双仓语义", "3. 成本与训练目标：C 与 J_train 的区别",
        "4. DRL构造器、严格插入、LNS与SCIP分别做什么", "5. 静态实验结果应该如何解释", "6. 低碳模块：公式、反事实、统计与条件结论",
        "7. 动态模块：事件、冻结语义、D0/D1/D2及验证", "8. 静态—低碳—动态如何组成硕士论文", "9. 汇报讲解模板与常见问答",
        "10. 证据索引、术语表与参考文献",
    ]: add_bullet(doc, t)
    page_break(doc)

    # 1
    add_heading(doc, "1  项目全景：从“拼车”到可审计的客货共运系统", 1)
    add_heading(doc, "1.1 研究对象", 2)
    add_para(doc, "研究对象是日间平峰时段的选择性客货联合取送问题：同一支具有客舱和货舱的车辆，在容量、时间窗、乘客在途时间、营业结束和最低派遣单量等约束下，同时服务乘客订单与货物订单。系统可以在执行前拒绝部分订单，但已接受订单必须有完整可行的取送方案。")
    add_table(doc, ["层次", "输入", "决策", "核心输出"], [
        ["静态", "一个批次内订单一次性已知", "接单、分车次、取送顺序", "可行路线、服务率、成本"],
        ["低碳", "静态路线 + 道路距离 + 载荷", "共享与客货分开反事实比较", "行驶总里程、用电、CO₂"],
        ["动态", "订单随时间释放，车辆正在执行", "实时接单、插入、后缀重排", "动态完成、在途插单、计划稳定性"],
    ], widths=[0.9, 2.2, 2.2, 2.1])
    add_heading(doc, "1.2 当前方法主线", 2)
    add_equation(doc, "静态：DRL快速构造  →  固定预算LNS修复  →  独立硬约束审计")
    add_equation(doc, "动态：事件状态更新  →  冻结已执行/当前操作  →  柔性后缀插入或重排  →  事件日志审计")
    add_para(doc, "这里的“先进性”不应只理解为用了深度学习。更有价值的是：模型把选择性服务、双容量、最低4单发车、有限实体车辆、多趟周转、低碳反事实和动态不可撤销执行统一到一个可复核框架中。")
    add_heading(doc, "1.3 一张图理解贡献链", 2)
    add_table(doc, ["运营痛点", "模型机制", "算法机制", "证据"], [
        ["平峰客运容量闲置，货运另行重复行驶", "客货共享、双仓容量、选择性接单", "DRL构造 + LNS", "多规模、深圳路网、低碳反事实"],
        ["新订单到来时车辆已在执行", "已执行历史与当前操作冻结", "D1保序插入、D2后缀重排", "共同实例、随机交通、独立事件审计"],
        ["减排结论容易被车型与电力因子影响", "能耗—载荷—碳换算边界", "固定路线车型敏感性", "阈值0.168 kWh/km及置信区间"],
    ], widths=[1.7, 2.0, 1.7, 1.9])
    page_break(doc)

    # 2
    add_heading(doc, "2  静态模型：集合、变量、约束与执行规则", 1)
    add_heading(doc, "2.1 订单、车辆与节点", 2)
    add_equation(doc, "R = R^P ∪ R^C,     N = |R|,     K = {1, …, K_max},     K_max = ceil(N / 6)")
    add_table(doc, ["符号", "含义", "当前设置/备注"], [
        ["R^P, R^C", "乘客订单集合、货物订单集合", "两类订单共同构成R"],
        ["N", "订单总数", "N=25/50/100/200等"],
        ["K", "候选车次索引集合", "不是实体车辆容量"],
        ["K_max", "允许使用的车次硬上限", "ceil(N/6)，来自代码DEFAULT_NUM_VEHICLE_RATIO=1/6"],
        ["Q^P, Q^C", "客舱容量、货舱容量", "15人、20单位"],
        ["[e_a, l_a]", "节点a的服务时间窗", "到达/开始服务需满足相应硬软规则"],
    ], widths=[1.2, 3.0, 2.7])
    add_para(doc, "K_max 最容易被误读。它是整个实例允许启用的车次预算，不是车辆客货容量，也不是解码时最多同时打开的订单数。代码中的 max_concurrent_open_orders=6 与 min_orders_per_dispatch=4 是另外两个控制量。", bold_prefix="K_max 最容易被误读。")
    add_heading(doc, "2.2 核心0-1变量", 2)
    add_equation(doc, "z_i, u_k, y_ik ∈ {0,1}")
    add_table(doc, ["变量", "等于1时的含义", "为什么需要"], [
        ["z_i", "订单i在执行前被接受", "选择性服务；允许主动拒单"],
        ["u_k", "车次k被启用", "计算派遣车次与启用成本"],
        ["y_ik", "订单i由车次k完整取送", "把接单决定与具体车次连接"],
    ], widths=[1.0, 3.1, 2.8])
    add_equation(doc, "Σ_{k∈K} y_ik = z_i,     y_ik ≤ u_k,     Σ_{i∈R} y_ik ≥ 4u_k")
    add_bullet(doc, "第一式：接受的订单必须且只能分配给一个车次；拒绝的订单不能偷偷出现在路线里。")
    add_bullet(doc, "第二式：若订单被分配给车次k，则该车次必须启用。")
    add_bullet(doc, "第三式：启用一个车次后，最终必须完整完成至少4个订单；这就是“硬4单”。")
    add_heading(doc, "2.3 路径与时间约束的口语解释", 2)
    add_table(doc, ["约束族", "数学/代码语义", "直观解释"], [
        ["取送先后", "pickup(i)先于delivery(i)", "不能先送后取"],
        ["同车完成", "同一订单取送由同一车次执行", "订单不能中途无定义换车"],
        ["双容量", "客舱和货舱分别累计", "乘客不占货舱，货物不占客舱"],
        ["乘客服务", "取件窗硬约束；在途≤70分钟；超直接行程≤30分钟", "限制等待和绕行"],
        ["车次时长", "单趟≤3小时，16:00前返场", "防止不可执行的超长路线"],
        ["并发开放", "同时已取未送订单≤6", "控制车内任务复杂度，不等于K_max"],
    ], widths=[1.1, 3.0, 2.8])
    page_break(doc)

    add_heading(doc, "2.4 一个N=50实例怎么读", 2)
    add_number(doc, "N=50，因此K_max=ceil(50/6)=9：最多允许启用9个车次。")
    add_number(doc, "某车次若启用，必须保证最终完整完成至少4个订单；3单不能先发车等待未来订单补齐。")
    add_number(doc, "一辆实体车辆返场并完成周转后可以执行下一趟；“车次”与“物理车辆”不是同一个概念。")
    add_number(doc, "解码过程中同时打开订单上限为6，它控制当前路线的已取未送任务数，不会把K_max改成6。")
    add_heading(doc, "2.5 为什么使用C，而不是C_report", 2)
    add_para(doc, "报告用总成本直接记为 C 更简洁、专业。此前的 C_report 只是为了提醒开发者“这是报告口径，不是训练损失”，但在论文公式中会增加不必要的下标。只要正文先定义 C 为原始量纲综合成本，就不需要 report 下标。")
    add_equation(doc, "C = C_E + C_P + C_C + c_K K_used + c_R N_R + c_U N_U + c_OT H_OT")
    add_table(doc, ["项", "含义", "当前系数/单位"], [
        ["C_E", "路线牵引用电或其货币化项", "由距离与载荷逐段计算"],
        ["C_P", "乘客送达迟到成本", "0.6 元/分钟"],
        ["C_C", "货物送达迟到成本", "0.06 元/分钟"],
        ["c_K K_used", "单位车次启用成本 × 实际启用车次", "c_K=20 元/车次"],
        ["c_R N_R", "显式拒单惩罚", "c_R=575 元/单"],
        ["c_U N_U", "接受后仍未完成的惩罚", "c_U=750 元/单"],
        ["c_OT H_OT", "营业结束后的超时惩罚", "c_OT=200 元/小时"],
    ], widths=[1.3, 3.2, 2.4])
    add_para(doc, "c_K 与 K_used 的区别：c_K 是每启用一个车次要付的单位成本；K_used 是实际启用多少个车次。因此 C_K=c_K·K_used。把二者写成同一个符号会把“单价”和“数量”混淆。")
    add_para(doc, "575、750、200等系数是当前代码中的政策/校准权重，用来形成明确的优化偏好；除非有企业账单或实测调查，不应宣称它们是深圳真实市场价格。750>575 表示“先接受后失约”比“执行前拒绝”更严重。")
    page_break(doc)

    # 3
    add_heading(doc, "3  报告成本与DRL训练目标为何不同", 1)
    add_heading(doc, "3.1 报告目标C", 2)
    add_para(doc, "C保留原始量纲，便于解释实际方案中距离、迟到、车次、拒单和超时分别贡献多少。它适合做结果表、算法横向比较和业务解释。")
    add_heading(doc, "3.2 训练目标J_train", 2)
    add_equation(doc, "J_train = C_E / Z_E^(N) + 2.5[C_P / Z_P^(N) + C_C / Z_C^(N)] + 3[c_K K_used / Z_K^(N)] + 575N_R + 750N_U + 200H_OT")
    add_table(doc, ["符号", "含义", "作用"], [
        ["Z_E^(N), Z_P^(N), Z_C^(N), Z_K^(N)", "随订单规模N设定的归一化尺度", "避免某一量纲因数值大而完全主导梯度"],
        ["1", "能耗权重", "保留路线效率"],
        ["2.5", "客货迟到权重", "更强调时效"],
        ["3", "派遣项权重", "抑制过度开车次"],
        ["575/750/200", "原始惩罚", "使拒单、失约与超时保持强约束倾向"],
    ], widths=[2.0, 2.7, 2.2])
    add_para(doc, "训练目标不是一个新的物理成本。它是一种为了稳定学习而做的数值标度与偏好加权；最终汇报仍应回到C及其分项。若把J_train称为“真实运营成本”，会混淆算法训练与业务核算。")
    add_heading(doc, "3.3 奖励与成本的符号方向", 2)
    add_para(doc, "强化学习通常最大化奖励，而本项目定义的是要最小化的代价。因此实现中可使用 reward = −J_train，或直接以J_train构造策略梯度损失。两种写法在方向一致时等价；汇报时说“最小化训练代价J_train”最不容易引起误解。")
    add_heading(doc, "3.4 一个数值例子", 2)
    add_para(doc, "假设某方案用8个车次、拒绝2单、无接受后未完成、超时0.5小时，并有C_E=60、C_P=12、C_C=3，则报告成本为：")
    add_equation(doc, "C = 60 + 12 + 3 + 20×8 + 575×2 + 750×0 + 200×0.5 = 1485")
    add_para(doc, "这个例子说明拒单惩罚在当前参数下占主要部分，所以算法优先提高可行服务量；但仍不能为多服务一单而违反硬约束。")
    page_break(doc)

    # 4
    add_heading(doc, "4  DRL、严格插入、LNS与SCIP：不是互相替代，而是不同角色", 1)
    add_heading(doc, "4.1 DRL构造器做什么", 2)
    add_para(doc, "DRL将一个完整解拆成逐步决策。编码器读取车场、取送节点、订单类型、时间窗、需求和配对关系；解码器根据当前时间、载荷、已访问状态、已取未送集合和剩余车次预算，选择下一个节点、返场或拒单动作。")
    add_table(doc, ["MDP要素", "项目中的具体含义"], [
        ["状态s_t", "当前位置/时间、客货载荷、已访问与已取状态、取件时刻、车次/车辆使用情况"],
        ["动作a_t", "访问车场、2N个取送节点之一或拒绝对应订单"],
        ["转移", "执行行驶与服务，更新时间、载荷和订单状态"],
        ["可行动作掩码", "屏蔽容量、时间窗、取送、硬4单、营业结束等不可行动作"],
        ["目标", "最小化J_train，同时生成完整可审计方案"],
    ], widths=[1.2, 5.7])
    add_heading(doc, "4.2 三个关键学习设计", 2)
    add_bullet(doc, "配对感知注意力：让取件节点与对应送达节点的表示直接关联，减少网络把订单当成两个无关节点。")
    add_bullet(doc, "完成可行性证书/viability mask：不仅看当前动作是否可走，还检查走完以后剩余取送、乘客在途、返场和硬4单是否仍有完成可能。")
    add_bullet(doc, "显式拒单动作：当服务某订单会破坏后续可行性时，允许在执行前拒绝，避免接受后未完成。")
    add_heading(doc, "4.3 四类算法的定位", 2)
    add_table(doc, ["方法", "主要作用", "优点", "局限"], [
        ["DRL", "快速生成全局初解", "推理快、可学习组合模式", "质量受训练分布影响"],
        ["严格插入", "按规则逐单放入可行位置", "解释强、无需训练", "规模大时枚举代价高，决策近视"],
        ["LNS", "破坏并重建已有解的局部片段", "固定短预算即可修复初解", "是改进器，不是问题模型本身"],
        ["SCIP", "求解混合整数规划并给出界/状态", "模型透明、可提供基准", "当前规模下300秒仍未证明最优"],
    ], widths=[1.0, 2.0, 2.0, 2.0])
    add_para(doc, "LNS是否是亮点？它不是模型创新的核心，但在当前证据链中是重要工程组件：N100中神经构造+0.5秒LNS比严格插入+0.5秒LNS快约5.62倍，同时保留较高服务率。PPT中应简洁呈现为“固定预算修复器”，不需要让LNS抢走DRL与动态方法的主线。")
    add_para(doc, "严格插入的意义：它既是可解释基线，也是LNS的常用修复算子。动态D1中的“保序插入”与静态严格插入思想相近，但其起点是车辆当前状态和冻结下一操作，不是从车场重新造一条静态路线。")
    page_break(doc)

    # 5
    add_heading(doc, "5  静态实验：哪些结论成立，哪些不能混用", 1)
    add_heading(doc, "5.1 历史四规模DRL结果（协议B）", 2)
    add_table(doc, ["规模", "服务率", "显式拒单率", "未完成率", "平均车次", "综合成本"], [
        ["N25", "85.256%", "14.744%", "0.000%", "4.1855", "2256.27"],
        ["N50", "88.849%", "11.151%", "0.000%", "7.9621", "3463.08"],
        ["N100", "84.388%", "15.569%", "0.043%", "14.8392", "9734.10"],
        ["N200", "85.863%", "11.416%", "2.721%", "27.5542", "18339.78"],
    ], widths=[0.8, 1.1, 1.2, 1.1, 1.1, 1.4])
    add_para(doc, "它们可以说明模型已训练到N200并具有规模趋势，但不能与最新hard-4/cost-v4结果直接拼成同一张精确优劣表；N200存在2.721%残留，也不能说全部解完全可行。")
    add_heading(doc, "5.2 最新统一协议的关键事实（协议A）", 2)
    add_table(doc, ["场景", "关键结果", "正确解读"], [
        ["N50，32例", "学习+0.5s LNS服务率99.479%；严格插入+10s LNS为100%", "短LNS显著修复初解；不是DRL质量全面最优"],
        ["N100，100例", "神经+0.5s LNS 98.330%；插入+0.5s LNS 99.150%", "神经路线略低0.82pp，但同机时间快约5.62倍"],
        ["SCIP N100，30例", "300s可行解等于严格插入热启动；未证明最优", "SCIP提供求解状态和界，不是“精确最优”"],
        ["深圳，128例", "神经+3s LNS 99.990%；全部路线通过审计", "真实道路拓扑+半合成订单，不是企业真实运营"],
    ], widths=[1.25, 3.25, 2.55])
    add_heading(doc, "5.3 消融与敏感性怎么读", 2)
    add_para(doc, "真实学习拒单消融为三训练种子、共同500例：学习相对规则平均+0.457个百分点，但两胜一负，不能说学习拒单稳定优于规则。PPT中A/B/C的92.4、89.7、86.9等值是视觉强化模拟数据，适合解释组件作用，不能替代真实消融。")
    add_para(doc, "真实窗口敏感性显示：乘客取件窗由0.5倍放宽至1.5倍，学习+短LNS服务率由99.146%增至99.625%，平均车辆数由8.417降至7.750。PPT中更平滑、点数更多的K_max与客货比例曲线是示意数据。")
    page_break(doc)

    # 6 low-carbon
    add_heading(doc, "6  低碳模块：从路线到用电、再到CO₂", 1)
    add_heading(doc, "6.1 低碳研究到底比较什么", 2)
    add_para(doc, "低碳模块不是单独再训练一个“碳模型”，而是在同一批深圳真实道路场景上构造两个运营反事实：①客运车与货运车分开服务；②同一共享车队共同服务客货订单。比较两者的道路行驶总里程、牵引用电与运营间接CO₂。")
    add_table(doc, ["方案", "车辆组织", "保留不变的内容", "要识别的差异"], [
        ["分开运营", "客运子问题、货运子问题分别求解", "同一订单、同一道路矩阵、同一服务约束", "重复返场与两套车辆移动"],
        ["共享运营", "双仓车辆联合服务", "订单总量、节点、时间窗与需求", "能否合并路径、减少低利用率里程"],
    ], widths=[1.1, 2.1, 2.4, 1.7])
    add_para(doc, "分开运营的客运和货运子问题各获得3秒LNS，共6秒；共享方案获得3秒。这个计算预算实际上偏向分开运营，因此共享结果不是因为给了更多搜索时间。")
    add_heading(doc, "6.2 逐路段能耗公式", 2)
    add_equation(doc, "η(W_ij) = η_0 [1 + W_ij / W_ref]")
    add_equation(doc, "E_ij = d_ij · η(W_ij),     E = Σ_(i,j) E_ij,     CO₂ = γE")
    add_table(doc, ["符号", "含义", "当前口径"], [
        ["d_ij", "路段i→j的道路距离", "来自深圳OSM有向驾驶图的最短路矩阵"],
        ["W_ij", "路段上的在载重量", "乘客按65 kg/人，货物按1 kg/需求单位"],
        ["η_0", "车辆空载基准能耗强度", "主分析0.18 kWh/km；情景参数，非深圳实测"],
        ["W_ref", "载荷归一化参考", "10,000 kg"],
        ["γ", "购入电力位置法排放因子", "广东2023：0.4419 kg CO₂/kWh"],
    ], widths=[1.0, 2.5, 3.5])
    add_para(doc, "为何用线性载荷修正？它提供一个透明、可复算的第一阶能耗近似，使路线距离和载荷共同影响用电。它不是车辆动力学仿真；若未来取得企业车型、速度、坡度和空调数据，应把η(W)重新校准。")
    add_heading(doc, "6.3 核算边界", 2)
    add_table(doc, ["纳入", "未纳入"], [
        ["运营阶段车辆牵引用电", "车辆制造、电池制造与报废"],
        ["广东位置法购入电力间接CO₂", "充电损耗、站场建筑能耗、驾驶员通勤"],
        ["道路行驶总里程与载荷", "拥堵速度、坡度、温度、空调等实测修正"],
    ], widths=[3.4, 3.4])
    add_para(doc, "因此论文中应使用“运营阶段牵引用电”和“位置法运营间接CO₂”，不要写成完整生命周期碳排放。")
    page_break(doc)

    add_heading(doc, "6.4 正式低碳结果怎么解释", 2)
    doc.add_picture(str(ASSET_DIR / "formal_low_carbon.png"), width=Inches(7.0))
    add_caption(doc, "图6-1  正式归档结果；三个指标的纵轴均为局部缩放，重点看配对差而非柱高视觉比例。")
    add_table(doc, ["指标", "分开运营", "共享运营", "共享改善", "95% CI（绝对差）"], [
        ["行驶总里程", "400.39 km", "390.24 km", "−10.16 km（−2.54%）", "[7.47, 12.86] km"],
        ["牵引用电", "72.62 kWh", "70.80 kWh", "−1.82 kWh（−2.51%）", "[1.33, 2.31] kWh"],
        ["运营间接CO₂", "32.09 kg", "31.28 kg", "−0.81 kg（−2.51%）", "[0.59, 1.03] kg"],
        ["完成订单", "49.906/50", "49.995/50", "共享略高", "—"],
        ["货运派遣替代量", "3.41车次/场景", "由共享车次吸收", "减少独立货运派遣", "非永久物理车辆数"],
    ], widths=[1.3, 1.2, 1.2, 1.7, 1.6])
    add_para(doc, "统计单元是场景，不是订单。三个神经训练种子先在每个场景内求均值，再对128个场景做10,000次配对bootstrap。这样不会把同一场景内高度相关的50个订单误当成50个独立重复。")
    add_heading(doc, "6.5 为什么共享减排不是无条件的", 2)
    doc.add_picture(str(ASSET_DIR / "break_even_mechanism.png"), width=Inches(6.7))
    add_caption(doc, "图6-2  机制示意。曲线形状用于解释阈值；0.168及置信区间来自正式固定路线敏感性。")
    add_para(doc, "共享运营通常通过减少重复里程获益，但它也可能让较大的共享车辆承担原本可由高效微型货车完成的任务。当独立货运车辆的基准能耗低于约0.168 kWh/km时，分开运营可能更省电；高于该阈值时，共享运营平均更省电。")
    add_equation(doc, "低碳条件 ≈ 共享减少的重复里程收益  >  被替代货运车型的能效优势")
    add_para(doc, "阈值0.168 kWh/km的95% bootstrap区间为[0.165, 0.171]。它比简单说“共享一定低碳”更有学术价值，因为揭示了组织模式与车辆技术共同决定环境绩效。")
    page_break(doc)

    add_heading(doc, "6.6 低碳模块最容易被问的五个问题", 2)
    add_number(doc, "为什么CO₂下降比例与用电几乎相同？因为主分析使用固定γ，CO₂=γE，因而比例变化相同。")
    add_number(doc, "0.18 kWh/km从哪里来？它是当前模型基准情景参数，不是深圳实测；已用公开车型区间做敏感性。")
    add_number(doc, "3.41代表少买3.41辆车吗？不是。它是每场景被共享车次吸收的货运派遣车次等价量。")
    add_number(doc, "128个场景真实吗？道路拓扑和距离矩阵真实；订单位置、时间窗和需求为半合成。")
    add_number(doc, "为什么PPT里差值更大？最新PPT的421.80→386.20 km等是视觉引导模拟数据；正式论文应使用400.39→390.24 km。")
    add_heading(doc, "6.7 对论文的贡献", 2)
    add_bullet(doc, "把“低碳导向”从背景口号变成可计算目标：路线→能耗→CO₂。")
    add_bullet(doc, "通过客货分开运营反事实识别共享组织的增量作用，而不是只报告一套路线的绝对排放。")
    add_bullet(doc, "用车型盈亏平衡阈值揭示减排成立条件，避免无条件结论。")
    add_bullet(doc, "形成可复现的实例级数据、bootstrap区间、敏感性表和核算来源。")
    page_break(doc)

    # 7 dynamic
    add_heading(doc, "7  动态模块：车辆已经在路上时，如何接入新订单", 1)
    add_heading(doc, "7.1 静态与动态的根本区别", 2)
    add_table(doc, ["问题", "静态", "动态"], [
        ["订单信息", "决策前全部可见", "按释放时刻逐步可见"],
        ["车辆状态", "从车场空载开始构造", "可能在行驶、服务、返场或周转"],
        ["已接受承诺", "整个方案一次生成", "接受后必须履约，不能随意撤销"],
        ["可改范围", "整条未执行路线", "只允许修改冻结当前操作后的柔性后缀"],
        ["评价重点", "服务率、成本、计算时间", "动态完成、在途插单、计划扰动、实时性"],
    ], widths=[1.2, 2.8, 3.0])
    add_para(doc, "动态章不是简单把静态DRL每隔几分钟重新跑一次。若无视车辆已经走过的路、正在驶向的下一站、车上乘客和已承诺订单，重算出的路线在物理上无法执行。")
    add_heading(doc, "7.2 离散事件与同刻顺序", 2)
    add_equation(doc, "运营事件完成  →  新订单释放  →  滚动决策  →  提交计划并冻结下一操作")
    add_table(doc, ["事件", "状态更新"], [
        ["车辆到站/服务完成", "更新位置、时间、载荷、订单状态"],
        ["新订单释放", "由unreleased变为pending，算法此时才可见"],
        ["答复截止", "仍未接受的订单必须给出拒绝/接受结果"],
        ["返场/周转完成", "车辆经过5分钟周转后才可执行下一趟"],
    ], widths=[1.7, 5.3])
    add_heading(doc, "7.3 请求状态机", 2)
    add_equation(doc, "unreleased → pending → accepted_unpicked → onboard → delivered")
    add_equation(doc, "pending → rejected  （终态）")
    add_bullet(doc, "未释放订单不可见，避免算法偷看未来。")
    add_bullet(doc, "已接受订单不可撤销，必须始终保留完整可行后续方案。")
    add_bullet(doc, "已取订单绑定原实体车辆，不能无定义换车。")
    page_break(doc)

    add_heading(doc, "7.4 冻结前缀与柔性后缀：动态模型的核心", 2)
    add_equation(doc, "ρ_v^k = ρ_(v,done)^k  ⊕  κ_v^k  ⊕  σ_v^k")
    add_table(doc, ["部分", "含义", "能否改变"], [
        ["ρ_done", "已经执行并写入事件日志的历史", "不能"],
        ["κ", "当前不可撤销操作：正在行驶的弧终点/到达时刻，或已开始服务的完成时刻", "不能"],
        ["σ", "当前操作之后尚未执行的计划后缀", "可按方法插入或有界重排"],
    ], widths=[1.2, 4.1, 1.6])
    add_para(doc, "例子：车辆正在A→B路段，新订单r释放。算法不能让车辆在半路瞬移去r的取件点；必须先到B。D1只能在B之后保持原节点相对顺序插入r的取送点；D2可以再移动一个尚未取件的旧订单对，为r腾出可行位置。")
    add_heading(doc, "7.5 D0、D1-SP、D2-SP、D2-MP的差别", 2)
    add_table(doc, ["方法", "活动车次可改范围", "主要问题", "定位"], [
        ["D0", "整趟锁定；新单只能等车场可用车", "过于保守，浪费在途容量", "早期锚点"],
        ["D1-SP", "锁定当前操作，保留旧后缀节点相对顺序，只插入新订单对", "灵活性有限", "最基础可执行动态方法"],
        ["D2-SP", "在D1基础上，允许一个旧的未取订单对移除重插", "计算增加但可行域扩大", "核心重排模块"],
        ["D2-MP2/4", "保留2或4个完整可行后缀候选", "计划池独立增益未稳定确认", "实现增强，不宜夸大"],
    ], widths=[1.0, 2.8, 2.0, 1.3])
    add_para(doc, "SP可理解为single plan：当前只保留一份后缀计划；MP是multiple plan：保留多份候选，以免一次局部选择过早封死后续空间。正式组件消融表明D2-SP相对D1-SP有稳定增益，而MP4相对D2-SP的区间跨0，所以当前最可靠的创新点是“有界柔性后缀重排”，不是“计划池一定有效”。")
    add_heading(doc, "7.6 硬约束如何继承", 2)
    add_bullet(doc, "硬4单仍成立：活动车次的最终承诺完成数不得低于4。")
    add_bullet(doc, "双容量、取送先后、乘客在途限制、闭场与单趟时长仍逐项检查。")
    add_bullet(doc, "实体车辆有限且允许返场后多趟复用；周转时间为5分钟。")
    add_bullet(doc, "每次计划变更都从当前非零载荷和车上订单开始回放，不能用“车场空载起步”的静态引擎冒充。")
    page_break(doc)

    add_heading(doc, "7.7 动态主结果：效果到底如何", 2)
    doc.add_picture(str(ASSET_DIR / "dynamic_main_result.png"), width=Inches(7.0))
    add_caption(doc, "图7-1  正式主层结果：5辆车、45分钟答复窗口；32个全新共同N50实例。")
    add_table(doc, ["方法", "完成订单", "活动车次插单", "车次", "整例计算时间"], [
        ["D0-E", "29.750", "0.000", "6.094", "基准"],
        ["D1-E", "33.125", "5.219", "5.688", "约0.561 s量级"],
        ["D2-MP-E", "34.281", "6.688", "5.594", "7.773 s量级"],
    ], widths=[1.3, 1.4, 1.5, 1.0, 1.6])
    add_bullet(doc, "D1相对D0多完成3.375单：只冻结已执行部分与当前操作，确实能释放活动车次的剩余容量。")
    add_bullet(doc, "D2-MP相对D1再多完成1.156单，95% CI [0.594, 1.750]，且车次没有增加。")
    add_bullet(doc, "D2-MP比D1多1.469个在途接入订单，说明收益来自真实活动车次，而非只在车场重做静态批处理。")
    add_bullet(doc, "D2在部分实例会变差，所以结论是平均改善，不是逐实例支配或全局最优。")
    add_heading(doc, "7.8 组件消融：重排和计划池谁更重要", 2)
    add_table(doc, ["方法", "动态完成", "活动插单", "整例时间", "相对解释"], [
        ["D1-SP", "14.125", "5.375", "0.544 s", "只保序插入"],
        ["D2-SP", "14.750", "5.938", "2.057 s", "+0.625动态单；CI不含0"],
        ["D2-MP2", "15.125", "6.125", "4.847 s", "计划池=2，点估计继续提高"],
        ["D2-MP4", "15.000", "6.000", "8.123 s", "相对D2-SP +0.250，CI跨0"],
    ], widths=[1.1, 1.3, 1.3, 1.2, 2.2])
    add_para(doc, "最严谨的结论：有界后缀重排是已被直接支持的核心模块；多计划池有合理方法动机，但独立增益尚未稳定确认。PPT中应把MP写成增强实现，不要把“候选越多越好”作为结论。")
    page_break(doc)

    add_heading(doc, "7.9 为什么完成更多却行驶更少", 2)
    doc.add_picture(str(ASSET_DIR / "dynamic_mechanism.png"), width=Inches(6.8))
    add_caption(doc, "图7-2  D2-MP相对D1的主层平均差。距离仍为实例原始单位，尚未校准为深圳公里。")
    add_table(doc, ["机制证据", "D2-MP−D1", "解释"], [
        ["总距离", "−6.305", "没有靠多跑里程换完成量"],
        ["空驶距离", "−9.053", "减少低利用率移动"],
        ["单位完成距离", "−0.467", "每完成一单所需里程下降"],
        ["客货混载距离", "+9.219", "更多路段同时承载客货"],
        ["总送达迟到", "+5.324分钟", "效率改善伴随少量时效权衡"],
    ], widths=[1.4, 1.4, 4.2])
    add_para(doc, "这组结果给动态章提供了机制贡献：后缀重排把部分仅载客或空驶移动重组为客货共同在载，而不是简单增加车次。不过这些距离是合成实例原单位，不能直接推成真实道路减碳；真实低碳结论应引用第6章深圳反事实。")
    add_heading(doc, "7.10 随机交通下是否仍成立", 2)
    add_table(doc, ["交通压力", "D2−D1活动插单", "D2−D1动态完成", "D2−D1行驶中插单"], [
        ["中等M", "+0.731 [0.254,1.292]", "+0.715 [0.252,1.235]", "+0.604 [0.204,1.056]"],
        ["高H", "+0.746 [0.352,1.221]", "+0.729 [0.346,1.190]", "+0.496 [0.129,0.894]"],
    ], widths=[1.1, 2.0, 2.0, 2.0])
    add_para(doc, "该试验使用16个全新N50实例、每个交通等级30次复制，共2880次随机运行。D2最大单次决策低于0.864秒，满足5秒计算门。高压力下迟到比例约增加0.535个百分点，说明动态收益与服务时刻稳定性之间存在真实权衡。")
    add_heading(doc, "7.11 服务承诺预算B10", 2)
    add_para(doc, "B10允许新计划把既有承诺服务时刻最多推迟10分钟。确定性条件下它能恢复大部分插单能力；但随机交通下仍有2.53%–6.99%的服务记录实际超预算。因此B10是计划层的服务政策，不是随机执行中的绝对兑现保证。")
    page_break(doc)

    add_heading(doc, "7.12 动态模块的创新价值与边界", 2)
    add_table(doc, ["可主张", "不应主张"], [
        ["在客货双容量、硬4单、有限实体车和多趟周转下统一动态执行语义", "动态插入或后缀重排本身世界首创"],
        ["冻结已执行历史和当前操作，只优化柔性后缀", "每次新单到来后全局重算整条路线"],
        ["D2相对D1平均提高动态完成与在途插单，并改善空驶/单位完成距离", "D2逐实例都更优或已达到在线全局最优"],
        ["独立事件日志审计验证承诺、载荷、原车送达和周转", "名义可行计划在随机交通中绝不迟到"],
    ], widths=[3.5, 3.4])
    add_para(doc, "与文献的关系：动态DARP已有冻结下一站、接受后必须服务、滚动插入与多计划方法；本项目的增量是把这些机制落到选择性客货共运、双仓、硬4单、返场周转和有限实体车的统一可审计框架中，并用共同实例分离D1、D2和计划池增益。")
    add_heading(doc, "7.13 动态章节建议结构", 2)
    for item in [
        "问题与事件状态：订单释放、车辆事件、请求状态机。",
        "模型：冻结前缀、当前不可撤销操作、柔性后缀与承诺约束。",
        "算法：D0/D1/D2-SP/D2-MP及计算预算。",
        "确认实验：共同实例主效应、组件消融、运营机制。",
        "稳健性：随机交通、实时性、B10承诺预算。",
        "边界：半合成需求、确定性名义计划与真实数据校准。",
    ]: add_number(doc, item)
    page_break(doc)

    # 8
    add_heading(doc, "8  静态、低碳与动态如何组成硕士论文", 1)
    add_table(doc, ["章节", "研究问题", "方法", "主要证据"], [
        ["第1章 绪论", "为何平峰客货共运值得研究", "问题背景与贡献定位", "政策、运营痛点、研究缺口"],
        ["第2章 文献", "现有SARP、学习构造、动态DARP与低碳研究做到哪里", "主题化综述", "模型—算法—环境—动态四条线"],
        ["第3章 静态模型", "如何选择性接单并生成硬约束可行路线", "双仓SARP-TW + 成本模型", "符号、约束、审计"],
        ["第4章 静态算法", "如何兼顾质量与响应时间", "DRL构造 + 短LNS + 基线", "N50/N100/深圳路网"],
        ["第5章 低碳评价", "共享在什么条件下节能减排", "运营反事实 + 能耗/碳换算 + 阈值", "128场景、bootstrap、车型敏感性"],
        ["第6章 动态扩展", "在执行中如何接入新订单", "冻结语义 + D1/D2 + 事件审计", "主效应、消融、随机交通"],
        ["第7章 结论", "方法、机制与管理启示", "综合讨论", "适用边界与下一步校准"],
    ], widths=[1.25, 2.25, 2.0, 1.5])
    add_heading(doc, "8.1 三部分之间不是并列拼盘", 2)
    add_equation(doc, "静态模型提供可行性基础  →  低碳模块解释组织价值  →  动态模块验证执行可用性")
    add_bullet(doc, "静态章回答“能不能排出可行共运路线”。")
    add_bullet(doc, "低碳章回答“共运相比客货分开，为什么及何时更低碳”。")
    add_bullet(doc, "动态章回答“订单逐步到来、车辆已在路上时，能否仍然兑现承诺并利用剩余容量”。")
    add_heading(doc, "8.2 论文核心创新建议表述", 2)
    add_number(doc, "建立包含双仓容量、选择性接单、硬4单派遣和多趟执行语义的客货共运模型。")
    add_number(doc, "形成DRL快速构造—固定预算LNS修复—独立硬约束审计的质量—响应时间方法链。")
    add_number(doc, "构建共享/分开运营反事实低碳评价，给出车型能效盈亏平衡条件。")
    add_number(doc, "提出冻结当前操作的动态柔性后缀重排，并通过组件消融和随机执行验证增量作用。")
    page_break(doc)

    # 9
    add_heading(doc, "9  组会汇报讲解模板", 1)
    add_heading(doc, "9.1 低碳页用90秒怎么讲", 2)
    add_para(doc, "“这里不是直接把总里程叫作低碳，而是做了完整的运营反事实。对同一批128个深圳真实路网半合成N50场景，分别求客货分开运营和共享运营。每条路线按路段距离与载荷计算牵引用电，再用广东2023位置法因子0.4419换算运营间接CO₂。正式结果显示共享平均减少10.16 km、1.82 kWh和0.81 kg CO₂。更重要的是，车型敏感性给出0.168 kWh/km的盈亏平衡点，所以结论不是共享无条件低碳，而是重复里程削减与被替代货运车型能效共同决定。”")
    add_heading(doc, "9.2 动态页用120秒怎么讲", 2)
    add_para(doc, "“静态方案假设订单一次性已知，但实际中新订单到来时车辆可能已在路上。因此动态模型把车辆计划分成已执行历史、当前不可撤销操作和柔性后缀。D0整趟锁定，D1只在保持原顺序的前提下插入新单，D2允许对未执行后缀做有界重排。32个共同N50实例中，D1相对D0多完成3.375单；D2相对D1再多1.156单，且车次不增加、空驶和单位完成距离下降。组件消融进一步表明真正稳定有效的是后缀重排，计划池的独立增益目前还不稳定。随机交通下动态完成增量仍得到确认，最大单次决策低于0.864秒。”")
    add_heading(doc, "9.3 老师可能追问", 2)
    add_table(doc, ["问题", "建议回答"], [
        ["为什么不用一个统一成本解释全部？", "训练目标、业务成本和碳核算的量纲不同；分别报告能避免未经标定的权重掩盖取舍。"],
        ["D2和LNS有什么区别？", "LNS是静态整解的离线/短预算改进器；D2从实时车辆状态出发，只改冻结当前操作后的动态后缀。"],
        ["动态结果能否说明低碳？", "只能说明实例原距离效率改善；真实低碳结论来自深圳道路反事实，二者证据边界不同。"],
        ["SCIP为什么不叫最优？", "90次300秒均到时限，未证明最优；当前仅提供可行解、界和求解状态。"],
        ["低碳差值为什么不大？", "2.5%左右是128场景配对平均且区间稳定；学术价值还在于阈值机制，而非只追求视觉差值。"],
    ], widths=[2.2, 4.8])
    page_break(doc)

    # 10
    add_heading(doc, "10  术语表、证据索引与参考文献", 1)
    add_heading(doc, "10.1 术语表", 2)
    add_table(doc, ["术语", "本项目含义"], [
        ["车次 trip", "一次从车场出发、执行取送并返回车场的完整任务；不同于实体车辆"],
        ["行驶总里程", "所有执行路段距离之和；PPT已用中文替代VKT"],
        ["严格插入", "只接受满足全部硬约束并保留完整完成可能的插入方案"],
        ["LNS", "大邻域搜索，通过破坏—修复改进现有完整解"],
        ["在途插单", "车辆离场或已开始执行后，新订单进入当前活动车次"],
        ["柔性后缀", "当前不可撤销操作之后、尚未执行且允许调整的节点序列"],
        ["位置法CO₂", "按所在地电网平均因子核算购入电力的运营间接排放"],
        ["反事实", "对同一场景比较另一种运营组织，识别方案差异"],
    ], widths=[1.5, 5.5])
    add_heading(doc, "10.2 主要证据文件", 2)
    for path, desc in [
        ("handoff/ppt_handoff_20261119/PROJECT_STATUS_AND_RESULTS.md", "静态主结果与可信边界"),
        ("experiments/shenzhen_low_carbon_20261119/analysis_v3/RESULTS.md", "正式低碳结果"),
        ("experiments/shenzhen_low_carbon_20261119/MODELING.md", "低碳模型与反事实"),
        ("experiments/shenzhen_low_carbon_20261119/SOURCES.md", "碳因子与车型来源"),
        ("thesis_research_20261107/dynamic_suffix_design_20261108.md", "动态执行语义与文献定位"),
        ("thesis_research_20261107/dynamic_factorial_confirmation_validation_20261109.md", "动态正式主效应"),
        ("thesis_research_20261107/dynamic_d2_component_ablation_result_20261112.md", "动态组件消融"),
        ("thesis_research_20261107/dynamic_stochastic_confirmation_result_20261112.md", "随机交通确认"),
        ("thesis_research_20261107/dynamic_operational_metrics_result_20261110.md", "运营里程与载荷机制"),
    ]:
        add_bullet(doc, f"{path}：{desc}")
    add_heading(doc, "10.3 关键外部参考", 2)
    refs = [
        "Li et al. (2014). The Share-a-Ride Problem: People and parcels sharing taxis. European Journal of Operational Research. DOI: 10.1016/j.ejor.2014.03.003.",
        "Ackermann & Rieck (2025). Multiple plan approach for a dynamic dial-a-ride problem. OR Spectrum. DOI: 10.1007/s00291-025-00809-y.",
        "Gaul, Klamroth & Stiglmayr (2021). Solving the Dynamic Dial-a-Ride Problem Using a Rolling-Horizon Event-Based Graph. DOI: 10.4230/OASIcs.ATMOS.2021.8.",
        "Schulz & Pfeiffer (2026). Efficient insertion and reoptimization algorithms for a customer-oriented dynamic dial-a-ride problem. DOI: 10.1007/s00291-026-00847-0.",
        "Bruzzone et al. (2023). Environmental and energy performance of integrated passenger–freight transport. DOI: 10.1016/j.trip.2023.100958.",
        "Grote et al. (2023; online 2021). Environmental benefits from shared-fleet logistics. DOI: 10.1080/13675567.2021.1942441.",
        "生态环境部、国家统计局（2025公告）：2023年电力二氧化碳排放因子；广东位置法因子0.4419 kg CO₂/kWh。",
    ]
    for ref in refs: add_number(doc, ref)
    p = add_para(doc, "官方电力因子：", size=9.5)
    add_hyperlink(p, "生态环境部公告PDF", "https://www.mee.gov.cn/xxgk2018/xxgk/xxgk01/202512/W020251231726284332528.pdf")
    page_break(doc)

    add_heading(doc, "附录A  正式数据与PPT视觉引导数据对照", 1)
    add_table(doc, ["主题", "正式归档数据", "PPT视觉引导数据", "使用规则"], [
        ["低碳里程", "400.39→390.24 km", "421.80→386.20 km", "论文只用正式值"],
        ["低碳用电", "72.62→70.80 kWh", "76.10→69.30 kWh", "论文只用正式值"],
        ["低碳CO₂", "32.09→31.28 kg", "33.63→30.62 kg", "论文只用正式值"],
        ["低碳阈值", "0.168 [0.165,0.171]", "PPT曾用0.158", "正式结论用0.168"],
        ["A/B/C消融", "真实拒单消融均值+0.457pp，两胜一负", "92.4/89.7/86.9等", "模拟值仅讲机制"],
        ["K_max/客货比敏感性", "正式窗口敏感性0.5/1.0/1.5倍", "多点平滑曲线", "曲线标注模拟"],
        ["SCIP", "N25/N50/N100历史30例；N100 300s未改善热启动", "四规模参考图将Gurobi更名SCIP", "不得暗示N200已正式运行"],
    ], widths=[1.2, 2.2, 2.1, 1.5], font_size=8.6)
    add_para(doc, "建议：组会可以用视觉引导数据帮助观众看清趋势，但答辩、论文和投稿图表应回到正式归档，或补做对应实验后再替换。")
    add_heading(doc, "附录B  一页复习清单", 1)
    for item in [
        "能否准确解释K_max、max open=6与hard-4的区别？",
        "能否说清C与J_train为什么不是同一个量？",
        "能否用一句话区分DRL、严格插入、LNS和SCIP？",
        "能否写出E_ij=d_ij·η0(1+W_ij/W_ref)与CO₂=γE？",
        "能否说明低碳阈值0.168为何使结论有条件？",
        "能否画出ρ=done⊕current⊕flex并解释每一段能否修改？",
        "能否说明D1与D2的唯一关键差别是“保序插入”与“有界重排”？",
        "能否解释动态主结果为何不是靠多开车完成更多订单？",
        "能否区分正式归档、历史协议和视觉引导数据？",
    ]: add_bullet(doc, "□ " + item)

    add_header_footer(doc)
    doc.core_properties.title = "客货运力共享项目学习手册：静态模型、低碳与动态优化"
    doc.core_properties.subject = "代码—模型—实验对照说明"
    doc.core_properties.author = "Codex（基于本地项目证据整理）"
    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build()
