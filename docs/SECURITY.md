# NIRA — Security & Privacy Architecture

## 1. Authentication & Access Control
- **Password Storage:** Argon2id (`argon2-cffi`, 64 MiB memory cost, 2 iterations) — plaintext passwords are never logged or stored.
- **Session Tokens:** Short-lived signed HS256 JWT access tokens + refresh tokens (`PyJWT`).
- **RBAC:** Workspace-scoped roles (`viewer < editor < admin < owner`) enforced server-side on every project, folder, document, citation, knowledge base, and backup endpoint.

## 2. Untrusted Input & File Security
- **Upload Validation:** Every uploaded file is checked for non-empty payload, maximum size (`MAX_UPLOAD_SIZE_MB`), extension allowlist, magic-byte file signature matching (PDF, DOCX/XLSX/PPTX/ZIP, PNG/JPEG/GIF/WEBP), NUL-byte rejection for text/TeX/CSV, and `<script>` / `onload=` sanitization check for SVGs.
- **Optional Malware Scanning:** ClamAV `INSTREAM` integration via `CLAMAV_HOST` / `CLAMAV_PORT`.
- **Safe ZIP Extraction:** Blocks `..` path traversal, absolute/drive-qualified paths, symbolic links, file count > 500, uncompressed size > 200 MB, and compression ratios > 100x (ZIP bomb protection).
- **Sandboxed LaTeX Compilation:** Blocks `\write18`, `\openout`, `\openin`, `\catcode`, and external `/etc/` / `C:\` `\input` payloads; enforces `-no-shell-escape` (or `tectonic -Z untrusted`), ephemeral temp directories, and execution timeouts.

## 3. Operational Security, Retention & Deletion
- **Rate Limiting & Headers:** Per-IP sliding-window rate limiter (`RATE_LIMIT_REQUESTS_PER_MINUTE`) plus `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, and `Referrer-Policy`.
- **Audit Logging:** `audit_logs` records registration, login successes/failures, storage backup exports, and account deletions.
- **Backup & Restore:** `LocalStorageBackend` provides ZIP snapshot backup and path-confined restore; Cloud Edition relies on S3/MinIO versioning & PostgreSQL backups.
- **Permanent Deletion:** `DELETE /api/v1/auth/me` purges owned storage objects, version files, workspace records, and user metadata.
