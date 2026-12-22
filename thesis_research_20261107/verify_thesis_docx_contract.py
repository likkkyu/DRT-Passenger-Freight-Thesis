#!/usr/bin/env python3
"""Verify the advisor DOCX's academic table, figure and equation contract."""

from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn


ROOT = Path(__file__).resolve().parent
DOCX = ROOT / "thesis_full_draft_20261121_advisor.docx"


def fail(message: str) -> None:
    print(f"[FAIL] {message}")
    raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("docx", nargs="?", type=Path, default=DOCX)
    parser.add_argument("--tables", type=int, default=10)
    parser.add_argument("--figures", type=int, default=7)
    args = parser.parse_args()
    if not args.docx.exists():
        fail(f"missing DOCX: {args.docx.name}")

    doc = Document(args.docx)
    if len(doc.tables) != args.tables:
        fail(f"expected {args.tables} tables, found {len(doc.tables)}")
    if len(doc.inline_shapes) != args.figures:
        fail(f"expected {args.figures} inline figures, found {len(doc.inline_shapes)}")

    for table_index, table in enumerate(doc.tables, start=1):
        borders = table._tbl.tblPr.find(qn("w:tblBorders"))
        if borders is None:
            fail(f"table {table_index}: missing three-line border declaration")
        edge_values = {
            edge: borders.find(qn(f"w:{edge}"))
            for edge in ("top", "left", "bottom", "right", "insideH", "insideV")
        }
        if edge_values["top"] is None or edge_values["top"].get(qn("w:val")) != "single":
            fail(f"table {table_index}: missing solid top rule")
        if edge_values["bottom"] is None or edge_values["bottom"].get(qn("w:val")) != "single":
            fail(f"table {table_index}: missing solid bottom rule")
        for edge, node in edge_values.items():
            if node is not None and node.get(qn("w:color"), "000000").upper() not in {"000000", "AUTO"}:
                fail(f"table {table_index}: non-black {edge} border")

        for row_index, row in enumerate(table.rows):
            for cell in row.cells:
                shd = cell._tc.get_or_add_tcPr().find(qn("w:shd"))
                fill = "FFFFFF" if shd is None else shd.get(qn("w:fill"), "FFFFFF").upper()
                if fill not in {"FFFFFF", "AUTO", "NIL"}:
                    fail(f"table {table_index}: colored cell fill {fill}")
                if row_index == 0:
                    tc_borders = cell._tc.get_or_add_tcPr().find(qn("w:tcBorders"))
                    bottom = None if tc_borders is None else tc_borders.find(qn("w:bottom"))
                    if bottom is None or bottom.get(qn("w:val")) != "single":
                        fail(f"table {table_index}: missing header middle rule")
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        color = run.font.color.rgb
                        if color is not None and str(color).upper() != "000000":
                            fail(f"table {table_index}: non-black text color {color}")

    with zipfile.ZipFile(args.docx) as archive:
        document_xml = archive.read("word/document.xml").decode("utf-8")
    omml_count = document_xml.count("<m:oMath")
    if omml_count < 500:
        fail(f"native OMML equation count unexpectedly low: {omml_count}")
    for token in (r"\\tag", r"\\mathcal", r"\\begin", r"\\end"):
        if token in document_xml:
            fail(f"literal TeX token remains in DOCX: {token}")

    print(
        "[PASS] DOCX contract: "
        f"tables={len(doc.tables)}, figures={len(doc.inline_shapes)}, "
        f"OMML_nodes={omml_count}, table_palette=black/white, style=three-line"
    )


if __name__ == "__main__":
    main()
