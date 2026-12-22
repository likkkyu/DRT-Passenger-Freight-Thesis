# 导师通读版 Word 排版与渲染审计（更新至2026-11-23）

## 1. 审计对象

- 权威 Markdown：`thesis_full_draft_20261120.md`
- Word 生成脚本：`build_thesis_advisor_docx.py`
- 导师通读版 Word：`thesis_full_draft_20261121_advisor.docx`
- Markdown SHA-256：`7bae9035d14c6970c498398a32c881dcd1c63854fc0d33f53ff98339379960b7`
- DOCX SHA-256：`2619351ba6d2133b435f1284b9815a1d85ffb92ff2cea393cf7752d57e60c487`
- DOCX 文件大小：3,243,459 bytes

该文件是导师通读版，不替代学校正式学位论文模板。封面作者、学号、学院、专业、导师、培养单位和答辩日期等信息仍待作者按学校要求补入。

## 2. 生成与渲染

DOCX 由 Pandoc 转换并经 `python-docx` 统一字体、页边距、标题、页眉页脚、表格、图片和元数据。正文中文使用 Songti SC，标题中文使用 Heiti SC，西文使用 Times New Roman。公式由 Pandoc 转换为 Word 原生 OMML；表格单元格中的行内公式采用 Unicode 数学文本，以避免 LibreOffice 丢失纯 OMML 单元格。

渲染时显式指定 Homebrew Fontconfig：

```bash
FONTCONFIG_FILE=/opt/homebrew/etc/fonts/fonts.conf \
python /Users/researcher/.codex/plugins/cache/openai-primary-runtime/documents/26.1119.11507/skills/documents/render_docx.py \
  thesis_full_draft_20261121_advisor.docx \
  --output_dir docx_render_qa_20261123_v11 \
  --emit_pdf
```

最终渲染为 112 页 PDF 和 112 张逐页 PNG。

## 3. 逐页视觉检查

已通过 7 张16页联系表覆盖检查全部 112 页，并对技术路线、模型、算法、表格和实验章节进行原尺寸复核。检查项包括：

1. 中文字体是否缺字或乱码；
2. 公式是否仍显示 TeX 源码、是否越过页边距、编号是否存在；
3. 表头、首列和末列是否缺失或被裁切；
4. 图件、图题和正文是否错位；
5. 算法伪代码、参考文献和附录是否被截断；
6. 章节换页和大段留白是否由显式分页造成。

检查结果：112 页均可读，未发现内容截断、表格缺列、图片缺失、公式越界或原始 TeX 泄漏。新增图1-1位于第17页，黑白技术路线及唯一图题完整；第33—34、39—41、47、77—78、80、82和89页的表格已按原尺寸核查。第35页的大面积留白来自第3章显式换页，不是内容丢失。

## 4. 结构与内容审计

- DOCX XML 可解析；10张表、7幅内嵌图片、503个OMML数学节点。
- 10张表均为白底黑字三线表：顶线和底线为黑色实线，表头下设黑色中线，无彩色底纹、彩色边框或彩色表内文字。
- 图片审计确认7幅图均为inline；新增技术路线同时保留600 dpi PNG、PDF和SVG版本。
- 标题样式计数：Heading 1 为 11 个、Heading 2 为 65 个、Heading 3 为 94 个。
- 单节、纵向页面；页边距左/右 0.90 英寸、上 0.85 英寸、下 0.80 英寸。
- XML 与 PDF 文本均未检出字面量 `\\tag`、`\\mathcal`、`\\begin`、`\\qquad`、`\\left` 或 `\\right` 等 TeX 控制词。
- `verify_thesis_manuscript.sh`全部通过：43条参考文献闭环；第3章式（3-1）—（3-53）连续；第4章式（4-1）—（4-13）连续；模型、算法、统计、叙事和数据可用性契约均通过。
- `verify_thesis_docx_contract.py`全部通过：10张表、7幅图、503个OMML节点；表格色板限定为黑白并满足三线表结构；未检出字面量TeX控制词。

## 5. 工具提示的处置说明

`a11y_audit.py` 报告 0 项高等级、10 项中等级提示。10 项均为“表格首行没有设置跨页重复表头”。生成脚本有意关闭 `w:tblHeader`：当前 LibreOffice 26.8 会在该文件中裁切带重复标志的中文表头，而关闭后 10 张表均能完整显示。导师通读版优先保证可见内容完整；进入学校 Word 模板后，应在 Microsoft Word 中重新测试并酌情恢复重复表头。

`table_geometry.py` 要求表格使用固定 DXA 宽度和显式网格，因此把当前 100% 百分比宽度、自适应布局报告为几何问题。该提示不表示渲染缺列；10 张表已逐页目视确认完整。正式模板定稿时若学校要求固定列宽，可再将各表转换为 DXA 网格。

`style_lint.py` 报告较多直接格式设置，这是生成脚本统一控制字体、图题、单元格和封面样式的结果。章节标题使用 Heading 1—3；目录条目、列表项、参考文献和附录清单使用普通/紧凑样式，不影响当前静态目录与正文阅读。

## 6. 当前结论与后续条件

该DOCX已达到导师通读和组内审阅所需的内容完整性与视觉可读性，可以作为当前论文阶段的可交付版本。正式送审前仍需：应用学校模板、补全身份信息、确定参考文献制式与自动目录页码、在Microsoft Word中做一次最终分页复核，并落实数据与新增代码的公开仓库、许可和永久标识符。

本轮生成、渲染与审计均为 CPU 任务，不需要 GPU。
