# 学位论文参考文献闭合与元数据核验（2026-11-21）

## 1. 核验范围

- 参考文献主表：43项；
- 标识符：42个DOI、1个OpenReview标识符；
- 正文来源：中英文摘要与第1章、第2—6章、附录证据索引；
- 核验维度：正文—题录双向闭合、DOI可解析性、题名、作者、卷年、卷期、页码或文章号。

## 2. 双向闭合结果

本地脚本“verify_thesis_citation_closure.py”逐个提取正文和主表中的DOI/OpenReview标识符，并对含括号的旧式Elsevier DOI执行平衡括号解析。核验结果为：

| 项目 | 结果 |
|---|---:|
| 参考文献编号 | 1—43连续 |
| 主表DOI | 42 |
| 正文已使用DOI | 42 |
| 主表OpenReview标识符 | 1 |
| 正文已使用OpenReview标识符 | 1 |
| 正文引用但主表缺失 | 0 |
| 主表收录但正文未引用 | 0 |
| 闭合检查 | PASS |

第43项Kassis等（2026）只用于附录中的程序化制图规范说明，不作为动态调度算法的理论依据；附录现已使用DOI链接，使该项能够被自动核验。

## 3. DOI与字段核验

42个DOI中，37项由Crossref成功解析，未发现DOI指向错误论文，也未发现题名、正式卷年、卷期或页码/文章号冲突。其余5项按出版平台补查：

| 序号 | Crossref状态 | 补查来源 | 结论 |
|---:|---|---|---|
| 3 | 请求限流（429） | Wiley出版页 | 题名、作者、2025卷期、文章号和DOI一致 |
| 9 | 请求限流（429） | ScienceDirect出版页 | 题名、4位作者、2013年225(1):1–11和DOI一致 |
| 12 | Crossref未收录 | Dagstuhl/OASIcs正式页面 | 作者、题名、卷96、8:1–8:16和DOI一致 |
| 36 | 初始提取被旧式括号截断 | ScienceDirect出版页 | 完整DOI为10.1016/S0191-2615(01)00014-5，题名及36(6):485–506一致 |
| 43 | arXiv/DataCite标识体系 | arXiv记录 | 题名、作者、年份、arXiv号与DOI一致 |

## 4. 已修正的题录与正文

| 类型 | 修正前 | 修正后 | 严重度 |
|---|---|---|---|
| 第14项作者首字母 | Ackermann M | Ackermann C | Critical |
| 第15项作者首字母 | Schulz S, Pfeiffer A | Schulz A, Pfeiffer C | Critical |
| 第4章占位题录 | Pfeiffer M | Pfeiffer C | Critical |
| 第2章文内简称 | Cordeau (2007) | Cordeau and Laporte (2007) | Warning |
| 第2章文内简称 | Cueto (2021) | Fermín Cueto et al. (2021) | Warning |

出版页确认第14项作者为Christian Ackermann和Julia Rieck，第15项作者为Arne Schulz和Christian Pfeiffer。第27项作者为Paula Fermín Cueto、Ivona Gjeroska、Albert Solà Vilalta和Miguel F. Anjos，因此正文采用“Fermín Cueto等”。

## 5. 仍需学校格式确定后处理

1. 当前核验对象是内容字段，不宣称已经满足学校的GB/T 7714标点和作者截断规则；
2. 学校若采用顺序编码制，应在排版稿中按首次出现顺序重排编号，并再次运行双向核验；
3. online-first与正式卷年不同的条目继续以正式卷年为主，并在必要时保留上线年份说明；
4. 第43项属于制图过程来源，最终是否保留在学位论文参考文献中可由学校AI辅助写作披露规则和导师意见决定；若删除，附录相应说明必须同步删除，不能形成孤立题录。

## 2026年12月修订稿复核（66项）

本次按当前参考文献主表逐条查询53个DOI，其中51项取得Crossref记录，第12、43项取得DataCite记录。按注册记录比对题名、列出的作者、出版年和已登记的卷期、页码或文章号。第55项注册记录将作者全名存入姓氏字段，会议名与丛书名属于不同著录层次。第7项沿用正式卷年2027，并标明2026年在线发表。以下七项作者首字母已在题录主表和学位论文中订正。

| 序号 | 更正后作者字段 | 登记来源 |
|---:|---|---|
| 2 | Ji W, Liu S, Han K | [Crossref](https://api.crossref.org/works/10.1016/j.tre.2024.103758) |
| 6 | Ishii Y, Kawase R | [Crossref](https://api.crossref.org/works/10.1007/s13177-025-00492-x) |
| 12 | Gaul D | [DataCite](https://api.datacite.org/dois/10.4230/OASIcs.ATMOS.2021.8) |
| 24 | van Doorn J M H | [Crossref](https://api.crossref.org/works/10.1287/trsc.2023.0111) |
| 27 | Gjeroska I | [Crossref](https://api.crossref.org/works/10.1002/net.22028) |
| 37 | Bomboi F | [Crossref](https://api.crossref.org/works/10.1007/s10288-021-00476-z) |
| 42 | Zheng M | [Crossref](https://api.crossref.org/works/10.1609/aaai.v36i9.21236) |

其余13项包括1条OpenReview和12项数据、政策及机构资料。已检查正文和附录中的相应链接。第48项补全发文题名，第53项按实引的政府公告附件著录，第54项改用深圳地铁2025年6月27日的年度报告发布页。OpenReview原链接出现访问验证，会议收录另据ICLR 2019官网复核。直接请求开放地图版权页与GPS示例页未取得内容，保留归档来源。Word题录的53个DOI均改为可打印的标识符并保留超链接。
