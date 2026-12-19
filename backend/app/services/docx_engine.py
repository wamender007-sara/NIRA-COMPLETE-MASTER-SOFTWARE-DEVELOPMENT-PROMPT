"""Module E — Word Studio Engine (python-docx + HTML/TipTap bridge + style checker)."""

from __future__ import annotations

import html
import re
from html.parser import HTMLParser
from io import BytesIO
from typing import Any

from docx import Document as DocxDocument
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt


def _add_page_number_field(paragraph) -> None:
    run = paragraph.add_run("Page ")
    run.font.size = Pt(9)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    r = paragraph.add_run()
    r.font.size = Pt(9)
    r._r.append(fld_begin)
    r._r.append(instr)
    r._r.append(fld_sep)
    r._r.append(fld_end)


def _add_toc_field(doc: DocxDocument) -> None:
    doc.add_heading("Table of Contents", level=1)
    p = doc.add_paragraph()
    run = p.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = 'TOC \\o "1-3" \\h \\z \\u'
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(fld_end)


class _TipTapHTMLToDocx(HTMLParser):
    """Parse TipTap semantic HTML into structured python-docx paragraphs, lists, and tables."""

    def __init__(self, doc: DocxDocument) -> None:
        super().__init__()
        self.doc = doc
        self.current_p = None
        self.bold = False
        self.italic = False
        self.underline = False
        self.list_mode: str | None = None
        self.in_table = False
        self.table_rows: list[list[str]] = []
        self.current_row: list[str] = []
        self.current_cell_buf: list[str] = []
        self.in_cell = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in {"h1", "h2", "h3"}:
            level = int(tag[1])
            self.current_p = self.doc.add_heading("", level=level)
        elif tag == "p":
            if not self.in_cell and self.list_mode is None:
                self.current_p = self.doc.add_paragraph()
        elif tag == "blockquote":
            self.current_p = self.doc.add_paragraph(style="Intense Quote")
        elif tag in {"strong", "b"}:
            self.bold = True
        elif tag in {"em", "i"}:
            self.italic = True
        elif tag == "u":
            self.underline = True
        elif tag == "ul":
            self.list_mode = "List Bullet"
        elif tag == "ol":
            self.list_mode = "List Number"
        elif tag == "li":
            self.current_p = self.doc.add_paragraph(style=self.list_mode or "List Bullet")
        elif tag == "table":
            self.in_table = True
            self.table_rows = []
        elif tag == "tr":
            self.current_row = []
        elif tag in {"td", "th"}:
            self.in_cell = True
            self.current_cell_buf = []
        elif tag == "br" and self.current_p is not None:
            self.current_p.add_run("\n")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {"h1", "h2", "h3", "blockquote", "li"}:
            self.current_p = None
        elif tag == "p" and not self.in_cell and self.list_mode is None:
            self.current_p = None
        elif tag in {"strong", "b"}:
            self.bold = False
        elif tag in {"em", "i"}:
            self.italic = False
        elif tag == "u":
            self.underline = False
        elif tag in {"ul", "ol"}:
            self.list_mode = None
        elif tag in {"td", "th"}:
            self.in_cell = False
            self.current_row.append("".join(self.current_cell_buf).strip())
        elif tag == "tr" and self.in_table:
            if self.current_row:
                self.table_rows.append(self.current_row)
        elif tag == "table" and self.in_table:
            self.in_table = False
            if self.table_rows:
                cols = max(len(r) for r in self.table_rows)
                tbl = self.doc.add_table(rows=len(self.table_rows), cols=cols)
                tbl.style = "Table Grid"
                for r_i, row in enumerate(self.table_rows):
                    for c_i in range(cols):
                        tbl.cell(r_i, c_i).text = row[c_i] if c_i < len(row) else ""

    def handle_data(self, data: str) -> None:
        if self.in_cell:
            self.current_cell_buf.append(data)
            return
        if not data:
            return
        if self.current_p is None:
            if not data.strip():
                return
            self.current_p = self.doc.add_paragraph()
        run = self.current_p.add_run(data)
        run.bold = self.bold
        run.italic = self.italic
        run.underline = self.underline


def build_docx(
    title: str,
    html_content: str = "",
    sections: list[dict[str, str]] | None = None,
    template: str = "academic",
    header_text: str = "",
    footer_text: str = "NIRA Research Manuscript",
    include_toc: bool = False,
    include_page_numbers: bool = True,
    footnotes: list[str] | None = None,
    references: list[str] | None = None,
) -> bytes:
    """Create a styled DOCX file from TipTap HTML or structured sections."""
    doc = DocxDocument()

    # Margins & base typography by template
    for section in doc.sections:
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0 if template != "ieee" else 0.75)
        section.right_margin = Inches(1.0 if template != "ieee" else 0.75)
        if header_text:
            hdr = section.header.paragraphs[0]
            hdr.text = header_text
            hdr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        if footer_text or include_page_numbers:
            ftr = section.footer.paragraphs[0]
            if footer_text:
                r = ftr.add_run(footer_text + "   ")
                r.font.size = Pt(9)
            if include_page_numbers:
                _add_page_number_field(ftr)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Times New Roman" if template in {"apa", "ieee", "academic"} else "Calibri"
    normal_style.font.size = Pt(11 if template != "apa" else 12)

    title_p = doc.add_heading(title, level=0)
    if template == "apa":
        title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    if include_toc:
        _add_toc_field(doc)

    if html_content.strip():
        parser = _TipTapHTMLToDocx(doc)
        parser.feed(html_content)
        parser.close()

    for sec in sections or []:
        if sec.get("heading"):
            doc.add_heading(sec["heading"], level=1)
        if sec.get("body"):
            for para in sec["body"].split("\n\n"):
                if para.strip():
                    doc.add_paragraph(para.strip())

    if footnotes:
        doc.add_heading("Notes & Footnotes", level=2)
        for i, note in enumerate(footnotes, start=1):
            doc.add_paragraph(f"[{i}] {note}")

    if references:
        doc.add_heading("References", level=1)
        for ref in references:
            doc.add_paragraph(ref)

    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def parse_docx(docx_bytes: bytes) -> dict[str, Any]:
    """Convert an uploaded DOCX into TipTap-compatible HTML and plain text."""
    doc = DocxDocument(BytesIO(docx_bytes))
    html_parts: list[str] = []
    plain_parts: list[str] = []

    for p in doc.paragraphs:
        text = p.text.strip()
        if not text:
            continue
        plain_parts.append(text)
        style_name = (p.style.name if p.style else "").lower()
        escaped = html.escape(text)
        if "heading 1" in style_name or style_name == "title":
            html_parts.append(f"<h1>{escaped}</h1>")
        elif "heading 2" in style_name:
            html_parts.append(f"<h2>{escaped}</h2>")
        elif "heading 3" in style_name:
            html_parts.append(f"<h3>{escaped}</h3>")
        elif "bullet" in style_name:
            html_parts.append(f"<ul><li>{escaped}</li></ul>")
        elif "number" in style_name:
            html_parts.append(f"<ol><li>{escaped}</li></ol>")
        else:
            html_parts.append(f"<p>{escaped}</p>")

    for tbl in doc.tables:
        rows_html = []
        for r in tbl.rows:
            cells_html = "".join(f"<td>{html.escape(c.text.strip())}</td>" for c in r.cells)
            rows_html.append(f"<tr>{cells_html}</tr>")
        html_parts.append(f"<table><tbody>{''.join(rows_html)}</tbody></table>")

    return {
        "html": "\n".join(html_parts) or "<p></p>",
        "text": "\n\n".join(plain_parts),
        "paragraph_count": len(plain_parts),
        "table_count": len(doc.tables),
    }


def check_grammar_and_style(text: str) -> list[dict[str, str]]:
    """Deterministic academic grammar and clarity checker."""
    issues: list[dict[str, str]] = []
    if not text.strip():
        return issues

    # Repeated consecutive words
    for match in re.finditer(r"\b([A-Za-z]+)\s+\1\b", text, flags=re.IGNORECASE):
        issues.append(
            {
                "type": "repetition",
                "excerpt": match.group(0),
                "suggestion": f"Remove duplicate word '{match.group(1)}'.",
            }
        )

    # Wordy phrases common in early drafts
    wordy_map = {
        "in order to": "to",
        "due to the fact that": "because",
        "at this point in time": "currently",
        "a large number of": "many",
        "in the event that": "if",
        "has the ability to": "can",
    }
    lowered = text.lower()
    for phrase, replacement in wordy_map.items():
        if phrase in lowered:
            issues.append(
                {
                    "type": "conciseness",
                    "excerpt": phrase,
                    "suggestion": f"Consider replacing '{phrase}' with '{replacement}'.",
                }
            )

    # Overlong sentences (> 42 words)
    for sent in re.split(r"(?<=[.!?])\s+", text.strip()):
        words = sent.split()
        if len(words) > 42:
            issues.append(
                {
                    "type": "readability",
                    "excerpt": " ".join(words[:10]) + "...",
                    "suggestion": f"Long sentence ({len(words)} words). Consider splitting for academic clarity.",
                }
            )

    # Passive voice indicator
    passive_matches = re.findall(r"\b(?:was|were|is|are|been)\s+\w+ed\b", text, flags=re.IGNORECASE)
    if len(passive_matches) > 4:
        issues.append(
            {
                "type": "voice",
                "excerpt": ", ".join(passive_matches[:3]),
                "suggestion": f"Detected {len(passive_matches)} passive constructions; active voice can strengthen claims where appropriate.",
            }
        )

    return issues
