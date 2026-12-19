"""Stages 3-6 automated tests: LaTeX, AI Research Assistant, Humanizer, Plagiarism, Citations, Knowledge Base, Data Lab, Diagrams."""

from __future__ import annotations

import base64
import io

from fastapi.testclient import TestClient

from app.services import (
    citation_engine,
    data_lab,
    diagram_engine,
    humanizer,
    knowledge_base,
    latex_engine,
    plagiarism_engine,
    research_assistant,
)


def test_latex_compilation_linting_and_security():
    # Dangerous shell-escape must be blocked
    blocked = latex_engine.compile_latex(r"\documentclass{article}\begin{document}\write18{rm -rf /}\end{document}")
    assert blocked["success"] is False
    assert blocked["engine"] == "security-guard"

    # Valid IEEE starter compiles to a real PDF
    tpl = latex_engine.LATEX_TEMPLATES["ieee"]
    compiled = latex_engine.compile_latex(tpl["tex"], tpl["bib"])
    assert compiled["success"] is True
    pdf_bytes = base64.b64decode(compiled["pdf_base64"])
    assert pdf_bytes.startswith(b"%PDF-")

    # Table generator & project ZIP export
    tbl_tex = latex_engine.generate_latex_table(["Model", "Score"], [["NIRA", "0.94"]], caption="Results")
    assert r"\toprule" in tbl_tex and "NIRA" in tbl_tex
    zip_bytes = latex_engine.export_latex_project_zip("ieee_demo", tpl["tex"], tpl["bib"])
    assert zip_bytes.startswith(b"PK")


def test_ai_research_assistant_and_humanizer():
    passages = [
        {
            "doc_id": "d1",
            "title": "Transformer Survey",
            "page_number": 4,
            "text": "Sparse attention reduces quadratic memory complexity from O(N^2) to O(N log N) on long academic texts.",
        }
    ]
    res = research_assistant.run_research_assistant(
        task="source_chat",
        prompt="How does sparse attention reduce memory complexity?",
        source_passages=passages,
        preferred_provider="local",
    )
    assert res["citations"]
    assert res["citations"][0]["page_number"] == 4
    assert "Transformer Survey" in res["answer"]

    # Humanizer must preserve citations and LaTeX math verbatim
    sample = "In order to test $E = mc^2$, we utilize the the method [1] and cite (Smith, 2024)."
    hum = humanizer.humanize_text(sample, mode="academic", preferred_provider="local")
    assert "$E = mc^2$" in hum["revised_text"]
    assert "[1]" in hum["revised_text"]
    assert "(Smith, 2024)" in hum["revised_text"]
    assert "the the" not in hum["revised_text"]
    assert len(hum["diff_hunks"]) >= 1


def test_citations_and_plagiarism_report():
    ref = {
        "id": "r1",
        "cite_key": "vaswani2017",
        "entry_type": "inproceedings",
        "title": "Attention Is All You Need",
        "authors": ["Ashish Vaswani", "Noam Shazeer"],
        "year": 2017,
        "venue": "NeurIPS",
        "volume": "30",
        "pages": "5998-6008",
        "doi": "10.5555/3295222.3295349",
    }
    assert "Vaswani" in citation_engine.format_citation(ref, "apa7")
    assert "Attention Is All You Need" in citation_engine.format_citation(ref, "ieee")
    assert "pp." in citation_engine.format_citation(ref, "harvard")

    bib = citation_engine.to_bibtex(ref)
    parsed = citation_engine.parse_bibtex(bib)
    assert len(parsed) == 1 and parsed[0]["cite_key"] == "vaswani2017"

    dups = citation_engine.detect_duplicate_references([ref, {**ref, "id": "r2"}])
    assert len(dups) == 1

    # Plagiarism detection & missing citation warning
    corpus = [
        {
            "id": "src1",
            "title": "Prior Paper",
            "text": "Sparse attention mechanisms reduce quadratic memory overhead across long scientific manuscripts.",
        }
    ]
    report = plagiarism_engine.analyze_similarity(
        "Sparse attention mechanisms reduce quadratic memory overhead across long scientific manuscripts.",
        internal_sources=corpus,
    )
    assert report["overall_similarity_pct"] > 50.0
    assert len(report["missing_citation_warnings"]) == 1
    assert report["coverage_disclosure"]["licensed_academic_databases"] is False

    pdf_report = plagiarism_engine.build_originality_report_pdf("Manuscript", report)
    assert pdf_report.startswith(b"%PDF-")


def test_knowledge_base_datalab_and_diagrams(test_client: TestClient):
    # Knowledge base local embedding & cosine retrieval
    e1 = knowledge_base.compute_local_embedding("quantum error correction surface codes")
    e2 = knowledge_base.compute_local_embedding("quantum error mitigation surface codes")
    e3 = knowledge_base.compute_local_embedding("culinary recipes pasta tomato")
    assert knowledge_base.cosine_similarity(e1, e2) > knowledge_base.cosine_similarity(e1, e3)

    # Data Lab EDA, cleaning, chart & PDF report
    csv_bytes = b"sample,temp,yield\nA,20,45.2\nB,25,52.1\nB,25,52.1\nC,30,\nD,35,68.4\n"
    df = data_lab.load_dataframe(csv_bytes, "exp.csv")
    df_clean, log = data_lab.clean_dataframe(df, ["drop_duplicates", "impute_mean"])
    assert len(df_clean) == 4
    assert len(log) == 2

    eda = data_lab.run_eda(df_clean)
    assert eda["rows"] == 4
    assert "temp" in eda["numeric_summary"]
    assert eda["correlations"]

    chart = data_lab.generate_scientific_chart(df_clean, chart_type="scatter", x_col="temp", y_col="yield")
    png_bytes = base64.b64decode(chart["image_base64"])
    assert png_bytes.startswith(b"\x89PNG")

    stat_pdf = data_lab.build_statistical_report_pdf("Experiment 1", eda, chart_png=png_bytes)
    assert stat_pdf.startswith(b"%PDF-")

    # Diagram generator
    diag = diagram_engine.generate_diagram(
        "research_methodology",
        "Literature Review -> Hypothesis -> Experiment -> Evaluation",
        preferred_provider="local",
    )
    assert diag["mermaid_code"].startswith("flowchart")

    # End-to-end API smoke check on authenticated endpoints
    reg = test_client.post(
        "/api/v1/auth/register",
        json={
            "email": "stage6@nira.edu",
            "full_name": "Dr. Maya Patel",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    ws_id = reg.json()["user"]["workspaces"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    proj = test_client.post(
        "/api/v1/projects",
        json={"workspace_id": ws_id, "name": "Bioinformatics Study"},
        headers=headers,
    ).json()

    col = test_client.post(
        "/api/v1/knowledge/collections",
        json={"project_id": proj["id"], "name": "Core Papers"},
        headers=headers,
    )
    assert col.status_code == 201
    col_id = col.json()["id"]

    doc = test_client.post(
        "/api/v1/documents",
        json={
            "project_id": proj["id"],
            "title": "CRISPR Paper",
            "doc_type": "note",
            "content_text": "CRISPR-Cas9 achieves targeted genome editing with guide RNA specificity.",
        },
        headers=headers,
    ).json()

    idx_res = test_client.post(
        f"/api/v1/knowledge/collections/{col_id}/index-document/{doc['id']}",
        headers=headers,
    )
    assert idx_res.status_code == 200 and idx_res.json()["chunks_indexed"] >= 1

    search_res = test_client.post(
        "/api/v1/knowledge/search",
        json={"collection_id": col_id, "query": "How does CRISPR achieve specificity?"},
        headers=headers,
    )
    assert search_res.status_code == 200
    assert search_res.json()["hits"][0]["title"] == "CRISPR Paper"
