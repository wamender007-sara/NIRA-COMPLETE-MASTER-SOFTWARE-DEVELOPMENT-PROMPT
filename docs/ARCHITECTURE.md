# NIRA — Architecture & Technical Decisions

**Product:** NIRA (Neural Intelligence for Research & Academia)  
**Tagline:** *"From Research Ideas to Intelligent Outcomes."*  
**Location:** `C:\Users\SARAVAN PRASANNA\.gemini\antigravity\scratch\nira`

---

## 1. Environment Findings (Inspected 2026-12-18)

| Tool / Runtime | Status on Host | Notes |
|---|---|---|
| Python (via `uv 0.11.9`) | `3.11.15` & `3.14.4` installed | Using Python 3.11 for maximum compatibility with document & scientific wheels (`PyMuPDF`, `python-docx`, `openpyxl`, `python-pptx`, `pandas`, `scipy`, `matplotlib`). |
| Node.js / npm | `v24.19.0` / `11.17.0` | Used for Vite + React + TypeScript frontend. |
| Docker | `29.8.2` | Used for Cloud Edition / containerized PostgreSQL, Redis, Celery, Nginx, TeXLive & LibreOffice. |
| Ollama | Installed (`AppData\Local\Programs\Ollama\ollama.exe`) | Supported as local AI provider via REST (`http://localhost:11434`). |
| Native `pdflatex` / `tectonic` / `soffice` / `tesseract` | Not installed natively on Windows host | Handled via dual strategy: automatic detection & sandboxed execution when present (or inside Docker), PLUS pure-Python fallback engines (ReportLab/Matplotlib TeX typesetter & slide-to-PDF renderer) so Local Edition works out of the box on Windows. |

---

## 2. Dual-Deployment Unified Architecture

NIRA uses a **single codebase** for both **Local Edition** and **Cloud Edition**, controlled purely through environment configuration (`NIRA_EDITION=local|cloud` and adapter settings):

| Concern | Local Edition (Zero-Config Default) | Cloud Edition (Docker Compose / Prod) |
|---|---|---|
| Database | SQLite (`nira_local.db`, WAL mode) or local PostgreSQL | PostgreSQL 16 (`DATABASE_URL=postgresql+psycopg://...`) |
| Storage | `LocalStorageBackend` (`./storage/`) with strict path-confinement | `S3StorageBackend` (S3 / MinIO / GCS-compatible object storage) |
| Background Jobs | In-process `ThreadPoolExecutor` job runner with DB-persisted `processing_jobs` | Redis + Celery distributed worker (`CELERY_BROKER_URL`) |
| AI Providers | Ollama (`localhost:11434`), Gemini/OpenAI if keys provided, plus Built-in Local Extractive/NLP Engine (no external calls required) | Gemini API (`GEMINI_API_KEY`), OpenAI-compatible API, Ollama |
| LaTeX & Conversion | Auto-detects `tectonic`/`pdflatex`/`soffice`; falls back to pure-Python ReportLab + Matplotlib math renderer | Sandboxed TeXLive (`-no-shell-escape`) + LibreOffice headless in worker container |

---

## 3. Repository Structure

```text
nira/
├── backend/
│   ├── app/
│   │   ├── api/            # Versioned FastAPI routers (/api/v1/*)
│   │   ├── core/           # Config, security (Argon2id, JWT, RBAC, rate limit), logging, storage
│   │   ├── db/             # SQLAlchemy 2.0 session, base, models, Alembic migrations
│   │   ├── services/       # Modular domain engines:
│   │   │   ├── pdf_engine.py
│   │   │   ├── docx_engine.py
│   │   │   ├── xlsx_engine.py
│   │   │   ├── pptx_engine.py
│   │   │   ├── zip_engine.py
│   │   │   ├── latex_engine.py
│   │   │   ├── ai_provider.py
│   │   │   ├── research_assistant.py
│   │   │   ├── humanizer.py
│   │   │   ├── plagiarism_engine.py
│   │   │   ├── citation_engine.py
│   │   │   ├── knowledge_base.py
│   │   │   ├── data_lab.py
│   │   │   └── diagram_engine.py
│   │   └── workers/        # Job queue abstraction + Celery tasks
│   ├── tests/              # Pytest automated test suite
│   ├── alembic/
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── api/            # Typed API client + TanStack Query hooks
│   │   ├── components/     # UI primitives, Layout (18-item sidebar), TipTap, Monaco, PDF.js, Mermaid
│   │   ├── pages/          # 18 workspace views + Auth + Project views
│   │   ├── store/          # Zustand stores (auth, theme, workspace, tabs)
│   │   └── lib/            # Utilities, shortcuts, formatters
│   ├── package.json
│   └── vite.config.ts
├── infra/
│   ├── docker-compose.yml
│   ├── Dockerfile.backend
│   ├── Dockerfile.frontend
│   └── nginx.conf
└── docs/
    ├── ARCHITECTURE.md
    ├── CHECKLIST.md
    ├── API.md
    ├── INSTALLATION.md
    ├── SECURITY.md
    ├── USER_GUIDE.md
    └── DEVELOPER_GUIDE.md
```

---

## 4. Key Architectural & Security Decisions

1. **Untrusted Input Isolation:** Every uploaded file is validated via magic bytes + extension allowlist + size limit before persistence. Archive extraction enforces path-traversal rejection, symlink blocking, max uncompressed size, max file count, and compression-ratio bomb checks.
2. **Sandboxed LaTeX Compilation:** Dangerous primitives (`\write18`, `\openout`, `\input|/etc/...`) are stripped/blocked pre-compile, `-no-shell-escape` is enforced, and each compile executes in an ephemeral temp directory with CPU/wall-time timeout.
3. **Citation & Anti-Fabrication Integrity:** AI Research Assistant, Citation Manager, Knowledge Base, and Plagiarism Checker strictly separate verified DOI lookups (Crossref), uploaded source excerpts (with document & page citations), and unverified draft suggestions. Never fabricates DOIs, authors, or experimental metrics.
4. **Password & Auth Security:** Argon2id (`argon2-cffi`) for password hashing; HS256 JWT access & refresh tokens; RBAC enforced on workspace and project boundaries (`owner`, `admin`, `editor`, `viewer`); audit log records sensitive actions.
5. **AI Humanizer Ethics:** Focuses on clarity, academic tone, flow, grammar, and citation/equation preservation with interactive sentence-level diff acceptance/rejection; explicitly does not promise AI-detector bypass.
