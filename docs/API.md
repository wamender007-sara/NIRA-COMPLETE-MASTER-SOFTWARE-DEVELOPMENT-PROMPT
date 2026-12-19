# NIRA — REST API Documentation

Base prefix: `/api/v1` (Interactive Swagger UI available at `/docs`).

## Authentication & Settings
- `POST /api/v1/auth/register` — Create user, default workspace & starter project
- `POST /api/v1/auth/login` — Obtain JWT access + refresh tokens
- `POST /api/v1/auth/refresh` — Rotate access token
- `GET /api/v1/auth/me` / `PATCH /api/v1/auth/me` / `DELETE /api/v1/auth/me`
- `GET /api/v1/auth/audit-logs`

## Workspaces, Projects & Collaboration (Module N)
- `GET /api/v1/workspaces`, `POST /api/v1/workspaces`
- `GET /api/v1/workspaces/{id}/overview`, `GET /api/v1/workspaces/{id}/backup`
- `GET/POST/PATCH/DELETE /api/v1/workspaces/{id}/members`
- `GET/POST/DELETE /api/v1/projects`, `GET/POST /api/v1/projects/{id}/folders`
- `GET/POST/PATCH/DELETE /api/v1/documents`, `POST /api/v1/documents/upload`, `GET /api/v1/documents/{id}/download`
- `GET /api/v1/documents/{id}/versions`, `POST /api/v1/documents/{id}/versions/{vid}/restore`
- `GET/POST /api/v1/documents/{id}/comments`

## Five-Format Document Engine (Modules B, C, D, E, F)
- **PDF Studio:** `/studio/pdf/create`, `/studio/pdf/inspect`, `/studio/pdf/merge`, `/studio/pdf/split`, `/studio/pdf/transform`, `/studio/pdf/convert`
- **Word Studio:** `/studio/word/build`, `/studio/word/parse`, `/studio/word/grammar-check`
- **Excel Studio:** `/studio/excel/build`, `/studio/excel/parse`, `/studio/excel/clean`, `/studio/excel/explain-formula`, `/studio/excel/export-csv`
- **PowerPoint Studio:** `/studio/pptx/themes`, `/studio/pptx/build`, `/studio/pptx/paper-to-slides`, `/studio/pptx/to-pdf`
- **ZIP Manager:** `/studio/zip/inspect`, `/studio/zip/create`, `/studio/zip/package-project`

## LaTeX, AI, Citations, Plagiarism, Knowledge Base, Data Lab & Diagrams
- **LaTeX (G):** `GET /latex/templates`, `POST /latex/compile`, `POST /latex/debug`, `POST /latex/table`, `POST /latex/export-zip`
- **AI (A & H):** `GET /ai/providers`, `GET /ai/research/tasks`, `POST /ai/research`, `GET /ai/humanizer/modes`, `POST /ai/humanizer`
- **Citations (J):** `GET/POST/DELETE /citations`, `POST /citations/doi-lookup`, `POST /citations/import-bibtex`, `GET /citations/export-bibtex`
- **Plagiarism (I):** `POST /plagiarism/check`, `POST /plagiarism/report-pdf`
- **Knowledge Base (K):** `GET/POST /knowledge/collections`, `POST /knowledge/collections/{cid}/index-document/{did}`, `POST /knowledge/search`, `GET/POST /knowledge/notes`
- **Data Lab (L):** `POST /datalab/analyze`, `POST /datalab/report-pdf`
- **Diagrams (M):** `GET /diagrams/types`, `POST /diagrams/generate`
