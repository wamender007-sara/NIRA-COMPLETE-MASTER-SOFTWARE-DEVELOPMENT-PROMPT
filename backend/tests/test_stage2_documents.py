"""Stage 2 automated tests: PDF, DOCX, XLSX, PPTX, ZIP engines + security guards."""

from __future__ import annotations

import io
import zipfile

import pytest

from app.services import docx_engine, pdf_engine, pptx_engine, xlsx_engine, zip_engine
from app.services.zip_engine import UnsafeArchiveError


def test_pdf_full_lifecycle():
    pdf1 = pdf_engine.create_research_pdf(
        title="Quantum Error Mitigation",
        authors=["A. Researcher", "B. Scientist"],
        abstract="We evaluate noise mitigation protocols across NISQ circuits.",
        sections=[
            {"heading": "1. Introduction", "body": "Quantum hardware experiences decoherence."},
            {"heading": "2. Results", "body": "Error rates dropped by 34% in trials."},
        ],
        references=["Preskill, J. (2018). Quantum Computing in the NISQ era."],
    )
    pdf2 = pdf_engine.create_research_pdf(title="Appendix Data", sections=[{"heading": "A1", "body": "Extra logs."}])

    info = pdf_engine.inspect_pdf(pdf1)
    assert info["page_count"] >= 1
    assert "Quantum Error Mitigation" in info["full_text"]

    merged = pdf_engine.merge_pdfs([pdf1, pdf2])
    assert pdf_engine.inspect_pdf(merged)["page_count"] == (
        pdf_engine.inspect_pdf(pdf1)["page_count"] + pdf_engine.inspect_pdf(pdf2)["page_count"]
    )

    rotated = pdf_engine.rotate_pages(merged, angle=90, pages_1based=[1])
    assert pdf_engine.inspect_pdf(rotated)["page_count"] >= 2

    watermarked = pdf_engine.add_watermark(merged, "DRAFT")
    hf = pdf_engine.add_headers_footers(watermarked, header_text="NIRA", footer_text="Preprint")
    annotated = pdf_engine.add_annotations(hf, [{"page": 1, "kind": "note", "text": "Check fig 1"}])
    comp = pdf_engine.compress_pdf(annotated)
    assert comp["compressed_bytes"] > 0

    parts = pdf_engine.split_pdf(merged, ["1", "2"])
    assert len(parts) == 2

    imgs = pdf_engine.pdf_to_images(pdf1, dpi=96)
    assert len(imgs) >= 1 and imgs[0][1].startswith(b"\x89PNG")

    docx_bytes = pdf_engine.pdf_to_docx(pdf1, title="Converted")
    parsed_docx = docx_engine.parse_docx(docx_bytes)
    assert "Quantum Error Mitigation" in parsed_docx["text"]


def test_docx_build_parse_and_grammar():
    docx_bytes = docx_engine.build_docx(
        title="Neural Architecture Study",
        html_content="<h1>Introduction</h1><p>This is <strong>bold</strong> academic prose.</p><ul><li>Point A</li></ul>",
        template="ieee",
        include_toc=True,
        footnotes=["Experiment run on 4 GPUs."],
        references=["Vaswani et al. (2017). Attention Is All You Need."],
    )
    parsed = docx_engine.parse_docx(docx_bytes)
    assert "Neural Architecture Study" in parsed["text"]
    assert "<h1>Introduction</h1>" in parsed["html"]

    issues = docx_engine.check_grammar_and_style("In order to test this the the model ran.")
    types = {i["type"] for i in issues}
    assert "repetition" in types
    assert "conciseness" in types


def test_xlsx_formulas_charts_cleaning_and_csv():
    sheets = [
        {
            "name": "Metrics",
            "rows": [
                ["Model", "Accuracy", "Loss"],
                ["Baseline", 0.81, 0.42],
                ["NIRA-Net", 0.93, 0.19],
                ["Mean", "=AVERAGE(B2:B3)", "=AVERAGE(C2:C3)"],
                ["Total", "=SUM(B2:B3)", "=MAX(C2:C3)"],
            ],
        }
    ]
    xlsx_bytes = xlsx_engine.build_workbook(
        sheets=sheets,
        charts=[{"sheet": "Metrics", "kind": "bar", "title": "Accuracy", "min_col": 2, "max_col": 2, "max_row": 3}],
        conditional_rules=[{"sheet": "Metrics", "range": "B2:B3", "type": "color_scale"}],
    )
    parsed = xlsx_engine.parse_workbook(xlsx_bytes)
    eval_rows = parsed["sheets"][0]["evaluated_rows"]
    assert eval_rows[3][1] == pytest.approx(0.87, rel=1e-4)
    assert eval_rows[4][1] == pytest.approx(1.74, rel=1e-4)

    csv_bytes = xlsx_engine.workbook_to_csv(xlsx_bytes)
    assert b"Baseline" in csv_bytes

    cleaned = xlsx_engine.clean_tabular_rows(
        [["Name", "Score"], [" A ", 10], ["A", 10], ["B", ""]],
        ["trim", "deduplicate", "fill_mean"],
    )
    assert len(cleaned["rows"]) == 3


def test_pptx_build_parse_paper_to_slides_and_pdf():
    slides = pptx_engine.paper_text_to_slides(
        "Abstract\nWe propose NIRA for scientific workflows. Accuracy improves by 18%.\n"
        "Methodology\nWe combine LaTeX, RAG, and statistical tooling.\n"
        "Conclusion\nNIRA reduces authoring time significantly.",
        title="NIRA Paper",
    )
    assert len(slides) >= 3
    pptx_bytes = pptx_engine.build_presentation("NIRA Paper", "Conference Deck", slides, theme="ieee_blue")
    parsed = pptx_engine.parse_presentation(pptx_bytes)
    assert parsed["slide_count"] >= 4

    pdf_res = pptx_engine.pptx_to_pdf(pptx_bytes, theme="ieee_blue")
    assert pdf_res["pdf_bytes"].startswith(b"%PDF-")


def test_zip_safe_creation_extraction_and_traversal_block():
    archive = zip_engine.create_zip_from_files(
        [("src/main.tex", b"\\documentclass{article}"), ("data/results.csv", b"a,b\n1,2")]
    )
    report = zip_engine.inspect_and_validate_zip(archive)
    assert report["valid"] is True
    assert report["entry_count"] == 2

    extracted = zip_engine.extract_zip_safe(archive)
    assert any(e["path"] == "src/main.tex" and "documentclass" in (e["preview"] or "") for e in extracted)

    # Path traversal archive must be blocked
    bad_buf = io.BytesIO()
    with zipfile.ZipFile(bad_buf, "w") as zf:
        zf.writestr("../../etc/passwd", "root:x:0:0")
    with pytest.raises(UnsafeArchiveError):
        zip_engine.inspect_and_validate_zip(bad_buf.getvalue())
