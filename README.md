# NIRA — Neural Intelligence for Research & Academia

> *"From Research Ideas to Intelligent Outcomes."*

NIRA is a full-stack, modular research and document productivity platform built with **React + TypeScript + Vite** and **Python + FastAPI + SQLAlchemy**, supporting both **Local Edition** (Windows/Linux) and **Cloud Edition** (Docker Compose with PostgreSQL, Redis, Celery, MinIO/S3, and Nginx) from a single codebase.

---

## Core Modules (A–N)

- **Module A — AI Research Assistant:** 16 academic workflows (topic exploration, research questions, hypotheses, methodology, gap analysis, proposal & abstract drafting, multi-document comparison) with page-grounded `[Document, p. N]` citations and strict anti-fabrication guardrails.
- **Module B — PDF Studio:** Create research PDFs, view with PDF.js, merge, split, compress, reorder/rotate pages, add watermarks, headers/footers, annotations, extract text/tables/images, OCR (Tesseract when available + embedded-text fallback), and convert to DOCX/PNG/text.
- **Module C — Excel Studio:** Editable XLSX workbooks, live formula evaluation (`SUM`, `AVERAGE`, `MIN`, `MAX`, `COUNT`, `STDEV`, `MEDIAN`), formula explanations, data cleaning, CSV import/export, conditional formatting, and embedded charts.
- **Module D — PowerPoint Studio:** Editable 16:9 PPTX decks, paper-to-slides generation, 4 themes, speaker notes, slide reordering, and PDF export.
- **Module E — Word Studio:** TipTap rich-text editor, bidirectional `python-docx` import/export, academic templates, automatic TOC/page-number fields, headers/footers, footnotes, and grammar/style diagnostics.
- **Module F — ZIP Project Manager:** Safe archive creation and extraction with path-traversal, symlink, and ZIP-bomb protection, nested previews, and project bundling (`full`, `latex`, `assets`).
- **Module G — LaTeX Scientific Studio:** Monaco editor with math symbol palette, BibTeX manager, IEEE/ACM/Thesis/Journal starters, static error diagnostics, sandboxed `tectonic`/`pdflatex` compilation (with built-in pure-Python TeX typesetter fallback), and ZIP export.
- **Module H — AI Humanizer:** 7 writing modes (`Academic`, `Professional`, `Technical`, `Simple English`, `Detailed`, `Concise`, `Conversational`) preserving citations and LaTeX equations with sentence-level accept/reject diffs.
- **Module I — Plagiarism & Similarity Checker:** Sentence/paragraph overlap matching, missing-citation warnings, explicit coverage-scope disclosure, and downloadable PDF originality reports.
- **Module J — Citation Manager:** IEEE, APA 7, MLA, Chicago, and Harvard formatting, Crossref DOI lookup, BibTeX import/export, and duplicate reference detection.
- **Module K — Research Knowledge Base:** Page-aware chunking, semantic vector search across collections, multi-paper Q&A with page citations, and research notes.
- **Module L — Scientific Data Laboratory:** CSV/XLSX upload, EDA summary stats, Shapiro-Wilk normality & Pearson correlation tests, data cleaning, publication-DPI Matplotlib charts, and PDF statistical reports.
- **Module M — AI Diagram Generator:** Editable Mermaid.js syntax and live SVG preview/export for flowcharts, UML, ER, architecture, block, DFD, and research methodology diagrams.
- **Module N — Project & Collaboration Management:** Workspaces, role-based permissions (`owner`, `admin`, `editor`, `viewer`), folders, document version history & restore, inline comments, activity timeline, and local ZIP backups.

---

## Quick Start (Local Edition)

### Backend
```powershell
cd backend
uv venv --python 3.11 .venv
uv pip install --python .venv\Scripts\python.exe -e ".[dev]"
copy .env.example .env
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Frontend
```powershell
cd frontend
npm install
npm run dev
```

Or on Windows, run both with:
```powershell
.\start-local.ps1
```

Open `http://127.0.0.1:5173` in your browser (API docs at `http://127.0.0.1:8000/docs`).

---

## Cloud Deployment (Docker Compose)

```bash
cd infra
# Configure POSTGRES_PASSWORD, JWT_SECRET_KEY, S3_*, CORS_ORIGINS, and optional GEMINI_API_KEY / OPENAI_API_KEY
docker compose up -d --build
```

---

## Running Tests

```powershell
# Backend (pytest)
cd backend
.venv\Scripts\python.exe -m pytest -v

# Frontend (TypeScript, Vitest, Vite production build)
cd frontend
npm run typecheck
npm run test
npm run build
```

---

## Documentation
- [Architecture & Technical Decisions](docs/ARCHITECTURE.md)
- [Installation & Deployment Guide](docs/INSTALLATION.md)
- [Security & Privacy Architecture](docs/SECURITY.md)
- [REST API Reference](docs/API.md)
- [User Guide](docs/USER_GUIDE.md)
- [Developer Guide](docs/DEVELOPER_GUIDE.md)
- [Module & Stage Checklist](docs/CHECKLIST.md)
