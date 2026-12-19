# NIRA — User & Developer Guide

## End-User Workflow ("From Research Ideas to Intelligent Outcomes")
1. **Sign up & Create Project:** Register in the auth portal; NIRA initializes your workspace and starter research project.
2. **Explore & Formulate (AI Research Assistant):** Select any of 16 workflows (Topic Exploration, Research Questions, Hypothesis, Gap Analysis, etc.). Attach project PDFs or notes for grounded `[Title, p. N]` citations.
3. **Collect & Index Literature (Knowledge Base & Citation Manager):** Upload PDFs in **My Research**, index them into a **Knowledge Base** collection for semantic Q&A, and verify references via Crossref DOI lookup or BibTeX in **Citation Manager**.
4. **Analyze Datasets (Scientific Data Lab & Excel Studio):** Upload CSV/XLSX datasets for EDA, Shapiro-Wilk normality checks, Pearson correlations, data cleaning, publication-DPI plots, and spreadsheet formula evaluation.
5. **Draft & Typeset (Word Studio, LaTeX Studio & AI Humanizer):** Author manuscripts in TipTap (Word Studio) or Monaco (LaTeX Studio) with live PDF.js preview, refine prose with sentence-level diff review in **AI Humanizer**, and generate architecture/methodology diagrams in **Diagram Generator**.
6. **Verify & Deliver (Plagiarism Checker, Presentation Studio & ZIP Manager):** Run internal/open-index similarity checks with missing-citation alerts, convert your paper into a 16:9 conference slide deck, and package the entire project into a validated ZIP bundle.

## Developer Extension Guide
- **Adding an AI Provider:** Implement a transport function in `backend/app/services/ai_provider.py` and register it in `generate_completion()`.
- **Adding a Document Format / Studio:** Add a pure service module in `backend/app/services/`, expose a router in `backend/app/api/`, register it in `app/main.py`, and add a corresponding route in `frontend/src/App.tsx` and `NAV_ITEMS` in `frontend/src/components/AppLayout.tsx`.
- **Running Automated Tests:**
  - Backend: `cd backend && .venv\Scripts\python.exe -m pytest -v`
  - Frontend: `cd frontend && npm run typecheck && npm run test && npm run build`
