"""Stage 8 end-to-end API connectivity and workflow tests across all NIRA studios."""

from __future__ import annotations

import base64

from fastapi.testclient import TestClient


def test_full_end_to_end_research_workflow(test_client: TestClient):
    # 1. Health check
    health = test_client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    # 2. Register researcher
    reg = test_client.post(
        "/api/v1/auth/register",
        json={
            "email": "e2e@nira.edu",
            "full_name": "Dr. E2E Researcher",
            "password": "StrongPassword123!",
            "workspace_name": "E2E Lab",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    ws_id = reg.json()["user"]["workspaces"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    # 3. Create project
    proj = test_client.post(
        "/api/v1/projects",
        json={"workspace_id": ws_id, "name": "E2E Research Pipeline"},
        headers=headers,
    ).json()
    pid = proj["id"]

    # 4. PDF Studio create + inspect
    pdf_res = test_client.post(
        "/api/v1/studio/pdf/create",
        json={
            "project_id": pid,
            "title": "E2E Quantum Paper",
            "authors": ["Dr. E2E"],
            "abstract": "Testing end-to-end PDF synthesis.",
            "sections": [{"heading": "Intro", "body": "Body text."}],
        },
        headers=headers,
    )
    assert pdf_res.status_code == 200
    pdf_bytes = base64.b64decode(pdf_res.json()["pdf_base64"])
    assert pdf_bytes.startswith(b"%PDF-")

    insp = test_client.post(
        "/api/v1/studio/pdf/inspect",
        files={"file": ("e2e.pdf", pdf_bytes, "application/pdf")},
        headers=headers,
    )
    assert insp.status_code == 200
    assert insp.json()["page_count"] >= 1

    # 5. Word Studio build + parse
    word_res = test_client.post(
        "/api/v1/studio/word/build",
        json={
            "project_id": pid,
            "title": "E2E Manuscript",
            "html_content": "<h1>Abstract</h1><p>Empirical study.</p>",
            "template": "apa",
        },
        headers=headers,
    )
    assert word_res.status_code == 200
    docx_bytes = base64.b64decode(word_res.json()["docx_base64"])
    assert docx_bytes.startswith(b"PK")

    # 6. Excel Studio build + formula eval
    xl_res = test_client.post(
        "/api/v1/studio/excel/build",
        json={
            "project_id": pid,
            "title": "E2E Metrics",
            "sheets": [{"name": "Data", "rows": [["Run", "Score"], ["R1", 10], ["R2", 20], ["Sum", "=SUM(B2:B3)"]]}],
        },
        headers=headers,
    )
    assert xl_res.status_code == 200
    assert xl_res.json()["sheets"][0]["evaluated_rows"][3][1] == 30

    # 7. PPTX Studio build + PDF export
    pptx_res = test_client.post(
        "/api/v1/studio/pptx/to-pdf",
        json={
            "title": "E2E Deck",
            "slides": [{"title": "Overview", "bullets": ["Point 1"], "notes": "Speak clearly"}],
            "save_to_project": False,
        },
        headers=headers,
    )
    assert pptx_res.status_code == 200
    assert pptx_res.content.startswith(b"%PDF-")

    # 8. LaTeX Studio compile + ZIP export
    tex_res = test_client.post(
        "/api/v1/latex/compile",
        json={"tex_source": r"\documentclass{article}\begin{document}\section{Hello}World\end{document}"},
        headers=headers,
    )
    assert tex_res.status_code == 200 and tex_res.json()["success"] is True

    # 9. Citations + Plagiarism PDF report
    bib_imp = test_client.post(
        "/api/v1/citations/import-bibtex",
        json={"project_id": pid, "bibtex": "@article{test2026,\n  author={Doe, J.},\n  title={Sample Study},\n  year={2026}\n}"},
        headers=headers,
    )
    assert bib_imp.status_code == 200 and bib_imp.json()["imported_count"] == 1

    plag_pdf = test_client.post(
        "/api/v1/plagiarism/report-pdf",
        json={
            "project_id": pid,
            "title": "E2E Originality",
            "text": "This is an original manuscript sentence evaluating NIRA workflows in practice.",
        },
        headers=headers,
    )
    assert plag_pdf.status_code == 200 and plag_pdf.content.startswith(b"%PDF-")

    # 10. Data Lab + Diagrams + ZIP Project Package + Local Backup
    dl = test_client.post(
        "/api/v1/datalab/analyze",
        files={"file": ("metrics.csv", b"x,y\n1,2\n2,4\n3,6\n", "text/csv")},
        data={"chart_type": "scatter", "x_col": "x", "y_col": "y"},
        headers=headers,
    )
    assert dl.status_code == 200 and dl.json()["eda"]["rows"] == 3

    diag = test_client.post(
        "/api/v1/diagrams/generate",
        json={"diagram_type": "flowchart", "prompt": "Input -> Process -> Output"},
        headers=headers,
    )
    assert diag.status_code == 200 and "flowchart" in diag.json()["mermaid_code"]

    zip_pkg = test_client.post(
        "/api/v1/studio/zip/package-project",
        json={"project_id": pid, "package_type": "full"},
        headers=headers,
    )
    assert zip_pkg.status_code == 200 and zip_pkg.content.startswith(b"PK")

    backup = test_client.get(f"/api/v1/workspaces/{ws_id}/backup", headers=headers)
    assert backup.status_code == 200 and backup.content.startswith(b"PK")
