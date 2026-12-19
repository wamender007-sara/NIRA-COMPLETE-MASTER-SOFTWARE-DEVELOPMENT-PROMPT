# NIRA — Installation & Deployment Guide

NIRA supports both **Local Edition** (Windows & Linux) and **Cloud Edition** (Docker Compose with PostgreSQL, Redis, Celery, MinIO/S3, and Nginx) from the same codebase.

---

## 1. Local Edition (Windows / Linux)

### Prerequisites
- Python 3.11+ (`uv` recommended)
- Node.js 22+ & npm
- Optional: [Ollama](https://ollama.com/) for local LLM inference (`http://localhost:11434`)
- Optional: `tectonic` or TeXLive (`pdflatex`), LibreOffice (`soffice`), and Tesseract (`tesseract`) — if absent, NIRA automatically uses its built-in pure-Python LaTeX/PDF/slide fallbacks.

### Backend Setup
```powershell
cd backend
uv venv --python 3.11 .venv
uv pip install --python .venv\Scripts\python.exe -e ".[dev]"
copy .env.example .env
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```

Or launch both together on Windows using:
```powershell
.\start-local.ps1
```

Open `http://localhost:5173` in your browser. Interactive OpenAPI docs are available at `http://127.0.0.1:8000/docs`.

---

## 2. Cloud Edition (Docker Compose)

```bash
cd infra
cp ../backend/.env.example .env
# Edit .env to set strong JWT_SECRET_KEY, POSTGRES_PASSWORD, S3 keys, and optional GEMINI_API_KEY / OPENAI_API_KEY
docker compose up -d --build
```

Services started:
- `nginx` (`:80`) — reverse proxy serving frontend & `/api/*`
- `backend` — FastAPI API connected to PostgreSQL & MinIO/S3
- `celery_worker` — Redis-backed background worker with TeXLive, LibreOffice & Tesseract installed
- `postgres` — PostgreSQL 16
- `redis` — Redis 7 broker
- `minio` — S3-compatible object storage (`:9000` API, `:9001` console)
