#!/usr/bin/env python3
"""Build a visually verified advisor-reading DOCX from the audited thesis Markdown."""

from __future__ import annotations

import argparse
import subprocess
import tempfile
import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "thesis_full_draft_20261120.md"
OUTPUT = ROOT / "thesis_full_draft_20261121_advisor.docx"
PANDOC = Path("/opt/anaconda3/bin/pandoc")
TITLE = "低碳导向下基于深度强化学习的需求响应式公交客货运力共享研究"
SUBTITLE = "Low-Carbon Passenger–Freight Capacity Sharing in Demand-Responsive Transit Using Deep Reinforcement Learning"
# The render/verification command must expose Homebrew's Fontconfig file so
# LibreOffice can resolve these system CJK fonts.  Word itself resolves the
# same explicit eastAsia mappings directly.
EAST_BODY = "Songti SC"
EAST_HEADING = "Heiti SC"


def set_run_font(run, western: str, east_asia: str, size: float, bold: bool | None = None) -> None:
    run.font.name = western
    run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), western)
    run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), western)
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east_asia)
    run._element.get_or_add_rPr().rFonts.set(qn("w:cs"), east_asia)
    run.font.size = Pt(size)
    run.font.color.rgb = RGBColor(0, 0, 0)
    if bold is not None:
        run.bold = bold


def set_style_font(style, western: str, east_asia: str, size: float, bold: bool = False) -> None:
    style.font.name = western
    style._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), western)
    style._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), western)
    style._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east_asia)
    style._element.get_or_add_rPr().rFonts.set(qn("w:cs"), east_asia)
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.color.rgb = RGBColor(0, 0, 0)


def style_by_id(styles, style_id: str, fallback_name: str):
    for style in styles:
        if style.style_id == style_id:
            return style
    return styles[fallback_name]


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top: int = 80, start: int = 90, bottom: int = 80, end: int = 90) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{margin}"))
        if node is None:
            node = OxmlElement(f"w:{margin}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_table_full_width(table) -> None:
    """Replace Pandoc's invalid 0% table width with an explicit 100% width."""
    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.insert(0, tbl_w)
    tbl_w.set(qn("w:type"), "pct")
    tbl_w.set(qn("w:w"), "5000")


def set_table_three_line_borders(table) -> None:
    """Apply an academic black-and-white three-line table frame."""
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.find(qn("w:tblBorders"))
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge, value, size in (
        ("top", "single", "12"),
        ("left", "nil", "0"),
        ("bottom", "single", "12"),
        ("right", "nil", "0"),
        ("insideH", "nil", "0"),
        ("insideV", "nil", "0"),
    ):
        node = borders.find(qn(f"w:{edge}"))
        if node is None:
            node = OxmlElement(f"w:{edge}")
            borders.append(node)
        node.set(qn("w:val"), value)
        node.set(qn("w:sz"), size)
        node.set(qn("w:space"), "0")
        node.set(qn("w:color"), "000000")


def set_cell_bottom_border(cell, size: str = "8") -> None:
    """Add the middle rule below a table header cell."""
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = tc_pr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    bottom = borders.find(qn("w:bottom"))
    if bottom is None:
        bottom = OxmlElement("w:bottom")
        borders.append(bottom)
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), size)
    bottom.set(qn("w:space"), "0")
    bottom.set(qn("w:color"), "000000")


def repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def disable_repeated_table_header(row) -> None:
    """Remove Pandoc's header-repeat flag, which clips header text in LO 26.8."""
    tr_pr = row._tr.get_or_add_trPr()
    for node in list(tr_pr.findall(qn("w:tblHeader"))):
        tr_pr.remove(node)


def keep_table_row_together(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    tr_pr.append(cant_split)


def add_page_number(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend((begin, instr, separate, text, end))
    set_run_font(run, "Times New Roman", EAST_BODY, 9)


def prepare_markdown() -> str:
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    if lines[0].strip() != f"# {TITLE}":
        raise RuntimeError("unexpected thesis title")
    lines = lines[1:]
    while lines and not lines[0].strip():
        lines.pop(0)
    if not lines or lines[0].strip() != f"## {SUBTITLE}":
        raise RuntimeError("unexpected English subtitle")
    lines = lines[1:]
    yaml = [
        "---",
        f'title: "{TITLE}"',
        f'subtitle: "{SUBTITLE}"',
        'date: "导师通读版  2026年12月"',
        "---",
        "",
        "# 目录",
        "",
        "- 摘要",
        "- Abstract",
        *[f"- {line[2:]}" for line in lines if re.match(r"^# 第[1-6]章 ", line)],
        "- 参考文献",
        "- 附录：证据与复现索引",
        "",
    ]
    # LibreOffice drops a DOCX table cell whose only payload is OMML.  Convert
    # inline TeX in Markdown table rows to Pandoc's Unicode plain-math form;
    # body equations remain native Word equations.
    math_cache: dict[str, str] = {}

    def table_math(match: re.Match[str]) -> str:
        tex = match.group(1)
        if tex not in math_cache:
            converted = subprocess.run(
                [str(PANDOC), "--from=markdown+tex_math_dollars", "--to=plain"],
                input=f"${tex}$",
                text=True,
                capture_output=True,
                check=True,
            ).stdout.strip()
            if not converted:
                raise RuntimeError(f"failed to convert table math: {tex}")
            math_cache[tex] = converted
        return math_cache[tex]

    lines = [
        re.sub(r"\\\((.+?)\\\)", table_math, line) if line.lstrip().startswith("|") else line
        for line in lines
    ]
    markdown = "\n".join(yaml + lines) + "\n"
    # Pandoc 2.12 does not reliably recognise the source's Word-friendly
    # \(...\) and \[...\] delimiters.  Normalize them to dollar math before
    # conversion, and rewrite equation tags into supported equation text so
    # that all mathematics becomes native OMML rather than literal TeX.
    markdown = markdown.replace(r"\[", "$$").replace(r"\]", "$$")
    markdown = markdown.replace(r"\(", "$").replace(r"\)", "$")
    markdown = re.sub(
        r"\\tag\{([^}]+)\}",
        lambda match: rf"\qquad \text{{({match.group(1)})}}",
        markdown,
    )
    return markdown


def convert_with_pandoc(markdown_path: Path, raw_docx: Path) -> None:
    command = [
        str(PANDOC),
        str(markdown_path),
        "--from=markdown+tex_math_dollars+raw_tex",
        "--to=docx",
        f"--resource-path={ROOT}",
        f"--output={raw_docx}",
    ]
    subprocess.run(command, cwd=ROOT, check=True)


def format_docx(raw_docx: Path, output: Path) -> None:
    doc = Document(raw_docx)
    styles = doc.styles
    normal_style = style_by_id(styles, "Normal", "Normal")
    title_style = style_by_id(styles, "Title", "Title")
    subtitle_style = None
    try:
        subtitle_style = style_by_id(styles, "Subtitle", "Subtitle")
    except KeyError:
        pass
    set_style_font(normal_style, "Times New Roman", EAST_BODY, 11)
    normal = normal_style.paragraph_format
    normal.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    normal.space_after = Pt(0)
    normal.first_line_indent = Pt(22)

    set_style_font(title_style, "Times New Roman", EAST_HEADING, 20, True)
    title_style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_style.paragraph_format.space_before = Pt(96)
    title_style.paragraph_format.space_after = Pt(24)

    for style_id, name, size, before, after in (
        ("Heading1", "Heading 1", 16, 12, 12),
        ("Heading2", "Heading 2", 14, 12, 8),
        ("Heading3", "Heading 3", 12, 10, 6),
        ("Heading4", "Heading 4", 11, 8, 4),
    ):
        heading_style = style_by_id(styles, style_id, name)
        set_style_font(heading_style, "Times New Roman", EAST_HEADING, size, True)
        fmt = heading_style.paragraph_format
        fmt.space_before = Pt(before)
        fmt.space_after = Pt(after)
        fmt.keep_with_next = True
        fmt.first_line_indent = Pt(0)
        if name == "Heading 1":
            fmt.page_break_before = True

    if subtitle_style is not None:
        set_style_font(subtitle_style, "Times New Roman", EAST_BODY, 12)
        subtitle_style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        subtitle_style.paragraph_format.space_after = Pt(18)

    for section in doc.sections:
        section.top_margin = Inches(0.85)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.9)
        section.right_margin = Inches(0.9)
        section.header_distance = Inches(0.35)
        section.footer_distance = Inches(0.35)
        header = section.header
        hp = header.paragraphs[0]
        hp.text = TITLE
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        for run in hp.runs:
            set_run_font(run, "Times New Roman", EAST_BODY, 8.5)
            run.font.color.rgb = RGBColor(89, 89, 89)
        footer = section.footer
        fp = footer.paragraphs[0]
        fp.clear()
        add_page_number(fp)

    # Pandoc emits title, subtitle and date before the TOC. Keep the cover isolated.
    nonempty = [p for p in doc.paragraphs if p.text.strip()]
    if len(nonempty) < 4 or nonempty[0].text.strip() != TITLE:
        raise RuntimeError("unexpected DOCX front matter")
    nonempty[0].style = title_style
    nonempty[1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in nonempty[1].runs:
        set_run_font(run, "Times New Roman", EAST_BODY, 11)
    nonempty[2].alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in nonempty[2].runs:
        set_run_font(run, "Times New Roman", EAST_BODY, 11)
    nonempty[2].add_run().add_break(WD_BREAK.PAGE)

    for paragraph in doc.paragraphs:
        text = paragraph.text.strip()
        style_name = paragraph.style.name if paragraph.style else ""
        p_fmt = paragraph.paragraph_format
        if style_name.startswith("Heading") or style_name in {"Title", "Subtitle"}:
            p_fmt.first_line_indent = Pt(0)
        elif text in {"目录", "Contents"}:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_fmt.first_line_indent = Pt(0)
            for run in paragraph.runs:
                set_run_font(run, "Times New Roman", EAST_HEADING, 16, True)
        elif text.startswith(("图", "表")) and len(text) < 180:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_fmt.first_line_indent = Pt(0)
            p_fmt.space_before = Pt(4)
            p_fmt.space_after = Pt(8)
            p_fmt.keep_together = True
            if re.match(r"^表\s*\d+-\d+\s", text):
                p_fmt.keep_with_next = True
            for run in paragraph.runs:
                set_run_font(run, "Times New Roman", EAST_BODY, 9.5)
        elif text.startswith(("关键词：", "Keywords:")):
            p_fmt.first_line_indent = Pt(0)
            p_fmt.space_before = Pt(6)

        # Keep image paragraphs with their following captions.
        if paragraph._p.xpath(".//w:drawing"):
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_fmt.first_line_indent = Pt(0)
            p_fmt.space_before = Pt(8)
            p_fmt.space_after = Pt(3)
            p_fmt.keep_with_next = True
            for drawing in paragraph._p.xpath(".//wp:inline/wp:extent"):
                max_width = int(Inches(6.5))
                cx = int(drawing.get("cx"))
                cy = int(drawing.get("cy"))
                if cx > max_width:
                    drawing.set("cx", str(max_width))
                    drawing.set("cy", str(round(cy * max_width / cx)))

    for table in doc.tables:
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = True
        set_table_full_width(table)
        set_table_three_line_borders(table)
        # Pandoc marks table headers as repeating. LibreOffice 26.8 currently
        # clips the text in such rows, so retain the source row but clear that
        # flag for this rendered advisor-reading copy.
        if table.rows:
            disable_repeated_table_header(table.rows[0])
        preceding = table._tbl.getprevious()
        caption = ("" if preceding is None else
                   "".join(element.text or "" for element in preceding.iter(qn("w:t"))))
        compact_experiment = bool(re.match(r"^表\s*5-(?:9|10)\b", caption))
        keep_table_together = compact_experiment or len(table.rows) <= 6
        for row_index, row in enumerate(table.rows):
            keep_table_row_together(row)
            for cell in row.cells:
                cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                set_cell_margins(cell)
                # Academic tables use black rules on a white field.  Explicit
                # white shading also neutralizes any theme color inherited
                # from Pandoc or the local Word installation.
                set_cell_shading(cell, "FFFFFF")
                if row_index == 0:
                    set_cell_bottom_border(cell)
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.first_line_indent = Pt(0)
                    paragraph.paragraph_format.space_after = Pt(0)
                    paragraph.paragraph_format.line_spacing = 1.1
                    if row_index == 0 or (keep_table_together and row_index < len(table.rows) - 1):
                        paragraph.paragraph_format.keep_with_next = True
                    if row_index == 0:
                        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    for run in paragraph.runs:
                        set_run_font(run, "Times New Roman", EAST_BODY, 8.5, row_index == 0)

    # Link each contents entry to its unique level-one heading.
    paragraphs = doc.paragraphs
    contents = next(i for i, block in enumerate(paragraphs) if block.text == "目录")
    headings = {block.text: block for block in paragraphs[contents + 1:]
                if block.style.style_id == "Heading1"}
    bookmark_id = max([0] + [int(value) for value in doc.element.xpath(
        ".//w:bookmarkStart/@w:id")])
    section = doc.sections[0]
    width = (section.page_width or Inches(8.27)) - section.left_margin - section.right_margin
    for entry in paragraphs[contents + 1:]:
        if entry.style.style_id == "Heading1":
            break
        heading = headings[entry.text]
        bookmark_id += 1
        name = f"ContentsTarget{bookmark_id}"
        start = OxmlElement("w:bookmarkStart")
        start.set(qn("w:id"), str(bookmark_id))
        start.set(qn("w:name"), name)
        end = OxmlElement("w:bookmarkEnd")
        end.set(qn("w:id"), str(bookmark_id))
        heading._p.append(start)
        heading._p.append(end)
        entry.paragraph_format.tab_stops.add_tab_stop(width, WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        entry.add_run("\t")
        field = OxmlElement("w:fldSimple")
        field.set(qn("w:instr"), f"PAGEREF {name} \\h")
        entry._p.append(field)
    update = OxmlElement("w:updateFields")
    update.set(qn("w:val"), "true")
    doc.settings.element.append(update)

    # Avoid personal metadata in the advisor-reading artifact.
    props = doc.core_properties
    props.title = TITLE
    props.subject = "硕士学位论文导师通读稿"
    props.author = ""
    props.last_modified_by = ""
    props.comments = "学校正式模板尚未应用"
    doc.save(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    output = parser.parse_args().output.resolve()
    with tempfile.TemporaryDirectory(prefix="thesis_docx_") as temp_dir:
        temp = Path(temp_dir)
        markdown = temp / "thesis.md"
        raw_docx = temp / "raw.docx"
        markdown.write_text(prepare_markdown(), encoding="utf-8")
        convert_with_pandoc(markdown, raw_docx)
        format_docx(raw_docx, output)
    print(output)


if __name__ == "__main__":
    main()
