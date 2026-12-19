"""Module D — PowerPoint Studio Engine (python-pptx + theme palettes + PDF export)."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from io import BytesIO
from pathlib import Path
from typing import Any

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt
from reportlab.lib.colors import HexColor
from reportlab.pdfgen import canvas

THEMES: dict[str, dict[str, str]] = {
    "academic_slate": {
        "name": "Academic Slate",
        "bg": "#0F172A",
        "accent": "#38BDF8",
        "title": "#F8FAFC",
        "body": "#CBD5E1",
        "card": "#1E293B",
    },
    "minimal_ivory": {
        "name": "Minimal Ivory",
        "bg": "#FAF9F6",
        "accent": "#1D4ED8",
        "title": "#0F172A",
        "body": "#334155",
        "card": "#FFFFFF",
    },
    "ieee_blue": {
        "name": "IEEE Conference Blue",
        "bg": "#0B2545",
        "accent": "#60A5FA",
        "title": "#FFFFFF",
        "body": "#DBEAFE",
        "card": "#13315C",
    },
    "midnight_lab": {
        "name": "Midnight Lab Emerald",
        "bg": "#090D16",
        "accent": "#10B981",
        "title": "#F1F5F9",
        "body": "#94A3B8",
        "card": "#111827",
    },
}


def _rgb(hex_color: str) -> RGBColor:
    h = hex_color.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def build_presentation(
    title: str,
    subtitle: str = "NIRA Research Presentation",
    slides: list[dict[str, Any]] | None = None,
    theme: str = "academic_slate",
) -> bytes:
    """Create a 16:9 widescreen PPTX presentation with themes, bullets, and speaker notes."""
    palette = THEMES.get(theme, THEMES["academic_slate"])
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    blank_layout = prs.slide_layouts[6]

    # Title Slide
    title_slide = prs.slides.add_slide(blank_layout)
    bg_fill = title_slide.background.fill
    bg_fill.solid()
    bg_fill.fore_color.rgb = _rgb(palette["bg"])

    tb = title_slide.shapes.add_textbox(Inches(1.0), Inches(2.1), Inches(11.3), Inches(2.0))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(40)
    p.font.bold = True
    p.font.color.rgb = _rgb(palette["title"])

    sub_box = title_slide.shapes.add_textbox(Inches(1.0), Inches(4.2), Inches(11.3), Inches(1.2))
    stf = sub_box.text_frame
    stf.word_wrap = True
    sp = stf.paragraphs[0]
    sp.text = subtitle
    sp.font.size = Pt(20)
    sp.font.color.rgb = _rgb(palette["accent"])

    # Content Slides
    for idx, slide_spec in enumerate(slides or [], start=1):
        slide = prs.slides.add_slide(blank_layout)
        s_fill = slide.background.fill
        s_fill.solid()
        s_fill.fore_color.rgb = _rgb(palette["bg"])

        # Top accent bar
        bar = slide.shapes.add_shape(1, Inches(0.8), Inches(0.55), Inches(1.2), Inches(0.08))
        bar.fill.solid()
        bar.fill.fore_color.rgb = _rgb(palette["accent"])
        bar.line.fill.background()

        # Slide title
        htb = slide.shapes.add_textbox(Inches(0.8), Inches(0.75), Inches(11.6), Inches(0.9))
        htf = htb.text_frame
        htf.word_wrap = True
        hp = htf.paragraphs[0]
        hp.text = slide_spec.get("title", f"Slide {idx}")
        hp.font.size = Pt(28)
        hp.font.bold = True
        hp.font.color.rgb = _rgb(palette["title"])

        # Card background for bullets
        card = slide.shapes.add_shape(1, Inches(0.8), Inches(1.75), Inches(11.7), Inches(4.9))
        card.fill.solid()
        card.fill.fore_color.rgb = _rgb(palette["card"])
        card.line.fill.background()

        btb = slide.shapes.add_textbox(Inches(1.15), Inches(2.05), Inches(11.0), Inches(4.3))
        btf = btb.text_frame
        btf.word_wrap = True
        bullets = slide_spec.get("bullets") or []
        if isinstance(bullets, str):
            bullets = [b.strip("-• ") for b in bullets.splitlines() if b.strip()]
        for b_i, bullet in enumerate(bullets):
            bp = btf.paragraphs[0] if b_i == 0 else btf.add_paragraph()
            bp.text = f"•  {bullet}"
            bp.font.size = Pt(18)
            bp.space_after = Pt(12)
            bp.font.color.rgb = _rgb(palette["body"])

        # Footer
        ftb = slide.shapes.add_textbox(Inches(0.8), Inches(6.9), Inches(11.7), Inches(0.4))
        fp = ftb.text_frame.paragraphs[0]
        fp.text = f"NIRA Studio  |  Slide {idx + 1}"
        fp.font.size = Pt(10)
        fp.font.color.rgb = _rgb(palette["accent"])

        # Speaker Notes
        notes = slide_spec.get("notes", "")
        if notes:
            slide.notes_slide.notes_text_frame.text = str(notes)

    buf = BytesIO()
    prs.save(buf)
    return buf.getvalue()


def parse_presentation(pptx_bytes: bytes) -> dict[str, Any]:
    """Extract editable slide titles, bullets, and speaker notes from PPTX."""
    prs = Presentation(BytesIO(pptx_bytes))
    slides_out = []
    for idx, slide in enumerate(prs.slides, start=1):
        texts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                t = shape.text_frame.text.strip()
                if t and not t.startswith("NIRA Studio"):
                    texts.append(t)
        title = texts[0] if texts else f"Slide {idx}"
        bullets = []
        for t in texts[1:]:
            for line in t.splitlines():
                clean = line.strip().lstrip("•- ").strip()
                if clean:
                    bullets.append(clean)
        notes = ""
        if slide.has_notes_slide:
            notes = slide.notes_slide.notes_text_frame.text.strip()
        slides_out.append({"index": idx, "title": title, "bullets": bullets, "notes": notes})
    return {"slide_count": len(slides_out), "slides": slides_out}


def paper_text_to_slides(
    paper_text: str,
    title: str = "Research Presentation",
    max_slides: int = 8,
) -> list[dict[str, Any]]:
    """Structure a research paper or abstract into conference presentation slides."""
    lines = [ln.strip() for ln in paper_text.splitlines() if ln.strip()]
    sections: list[tuple[str, list[str]]] = []
    current_heading = "Research Overview"
    current_sents: list[str] = []

    heading_pattern = re.compile(
        r"^(?:#{1,3}\s+|(?:\d+\.?\s+)?)?(Abstract|Introduction|Background|Related Work|Methodology|Methods|Experimental Setup|Results|Evaluation|Discussion|Conclusion|Future Work)\b[:\s]*$",
        re.IGNORECASE,
    )

    for ln in lines:
        m = heading_pattern.match(ln)
        if m:
            if current_sents:
                sections.append((current_heading, current_sents))
            current_heading = m.group(1).title()
            current_sents = []
        else:
            sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", ln) if len(s.strip()) > 12]
            current_sents.extend(sents or [ln])

    if current_sents:
        sections.append((current_heading, current_sents))

    if not sections:
        sections = [
            ("Research Problem & Motivation", ["Define core research objective and scope."]),
            ("Proposed Methodology", ["Detail experimental protocol and system architecture."]),
            ("Key Findings & Conclusion", ["Summarize empirical outcomes and future work."]),
        ]

    slides: list[dict[str, Any]] = []
    for heading, sents in sections[:max_slides]:
        bullets = [s[:180] for s in sents[:5]]
        notes = " ".join(sents[:4])
        slides.append({"title": heading, "bullets": bullets, "notes": notes})
    return slides


def pptx_to_pdf(pptx_bytes: bytes, theme: str = "academic_slate") -> dict[str, Any]:
    """
    Export PPTX to PDF via headless LibreOffice when available;
    otherwise render widescreen slides cleanly via ReportLab fallback.
    """
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice:
        with tempfile.TemporaryDirectory(prefix="nira_pptx_") as tmp:
            in_path = Path(tmp) / "deck.pptx"
            in_path.write_bytes(pptx_bytes)
            proc = subprocess.run(
                [soffice, "--headless", "--convert-to", "pdf", "--outdir", tmp, str(in_path)],
                capture_output=True,
                text=True,
                timeout=45,
                check=False,
            )
            out_pdf = Path(tmp) / "deck.pdf"
            if proc.returncode == 0 and out_pdf.is_file():
                return {"engine": "libreoffice", "pdf_bytes": out_pdf.read_bytes()}

    # Pure-Python widescreen slide-to-PDF renderer fallback
    parsed = parse_presentation(pptx_bytes)
    palette = THEMES.get(theme, THEMES["academic_slate"])
    w, h = 960, 540  # 16:9 points
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=(w, h))

    for idx, slide in enumerate(parsed["slides"], start=1):
        c.setFillColor(HexColor(palette["bg"]))
        c.rect(0, 0, w, h, fill=1, stroke=0)

        c.setFillColor(HexColor(palette["accent"]))
        c.rect(54, h - 54, 72, 4, fill=1, stroke=0)

        c.setFillColor(HexColor(palette["title"]))
        c.setFont("Helvetica-Bold", 24)
        c.drawString(54, h - 92, slide["title"][:75])

        c.setFillColor(HexColor(palette["card"]))
        c.roundRect(54, 62, w - 108, h - 180, 10, fill=1, stroke=0)

        c.setFillColor(HexColor(palette["body"]))
        c.setFont("Helvetica", 15)
        y = h - 155
        for b in slide["bullets"][:8]:
            if y < 86:
                break
            c.drawString(78, y, f"•  {b[:95]}")
            y -= 34

        c.setFillColor(HexColor(palette["accent"]))
        c.setFont("Helvetica", 10)
        c.drawString(54, 28, f"NIRA Presentation Export  |  Slide {idx}")
        c.showPage()

    c.save()
    return {"engine": "reportlab-fallback", "pdf_bytes": buf.getvalue()}
