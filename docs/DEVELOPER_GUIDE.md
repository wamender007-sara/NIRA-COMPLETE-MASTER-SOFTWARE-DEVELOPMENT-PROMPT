# NIRA — Developer Documentation

## 1. Repository Layout
- `backend/app/core/`: Environment config (`config.py`), Argon2id/JWT/RBAC/upload validation/rate limiting (`security.py`), dual Local/S3 storage (`storage.py`), structured file/stream logging (`logging_config.py`).
- `backend/app/db/`: SQLAlchemy 2.0 declarative models (`models.py`), dynamic engine/session factory (`session.py`), Alembic configuration (`alembic/`).
- `backend/app/services/`: Independent domain engines for Modules A–M (`pdf_engine.py`, `docx_engine.py`, `xlsx_engine.py`, `pptx_engine.py`, `zip_engine.py`, `latex_engine.py`, `ai_provider.py`, `research_assistant.py`, `humanizer.py`, `plagiarism_engine.py`, `citation_engine.py`, `knowledge_base.py`, `data_lab.py`, `diagram_engine.py`).
- `backend/app/api/`: FastAPI v1 routers (`auth.py`, `workspaces.py`, `documents_studio.py`, `latex.py`, `ai.py`, `citations_plagiarism.py`, `knowledge_datalab_diagrams.py`).
- `backend/app/workers/`: Dual-mode background job runner (`job_runner.py` ThreadPool + `celery_app.py` Celery/Redis).
- `frontend/src/`: React + TypeScript + Vite SPA with Zustand store (`store/useAppStore.ts`), typed API client (`api/client.ts`), and 18 workspace/studio pages (`pages/`).
- `infra/`: Dockerfiles, `docker-compose.yml`, and `nginx.conf` for Cloud Edition.

## 2. Running Automated Tests
```powershell
# Backend (13 test cases covering Stages 1-8)
cd backend
.venv\Scripts\python.exe -m pytest -v

# Frontend (TypeScript check, Vitest, Production Vite bundle)
cd frontend
npm run typecheck
npm run test
npm run build
```

## 3. Database Migrations (Alembic)
```powershell
cd backend
.venv\Scripts\alembic.exe revision --autogenerate -m "describe_change"
.venv\Scripts\alembic.exe upgrade head
```

## 4. Extending Modules
1. Add pure business logic in `backend/app/services/<module>.py`.
2. Add Pydantic request schemas & routes in `backend/app/api/` and include the router in `app/main.py`.
3. Add a React page in `frontend/src/pages/` and register its route in `App.tsx` and `NAV_ITEMS` in `AppLayout.tsx`.
4. Add unit and API integration tests under `backend/tests/`.
