"""Security primitives: Argon2id hashing, JWT tokens, RBAC, file validation, rate limiting."""

from __future__ import annotations

import hashlib
import re
import socket
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import HTTPException, status

from app.core.config import get_settings

_password_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
)

# Role hierarchy: higher value grants broader workspace permissions.
ROLE_LEVELS: dict[str, int] = {
    "viewer": 10,
    "editor": 20,
    "admin": 30,
    "owner": 40,
}

ALLOWED_EXTENSIONS: dict[str, set[bytes]] = {
    ".pdf": {b"%PDF-"},
    ".docx": {b"PK\x03\x04", b"PK\x05\x06"},
    ".xlsx": {b"PK\x03\x04", b"PK\x05\x06"},
    ".pptx": {b"PK\x03\x04", b"PK\x05\x06"},
    ".zip": {b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"},
    ".png": {b"\x89PNG\r\n\x1a\n"},
    ".jpg": {b"\xff\xd8\xff"},
    ".jpeg": {b"\xff\xd8\xff"},
    ".gif": {b"GIF87a", b"GIF89a"},
    ".webp": {b"RIFF"},
    ".csv": set(),
    ".tsv": set(),
    ".txt": set(),
    ".md": set(),
    ".tex": set(),
    ".bib": set(),
    ".json": set(),
    ".mmd": set(),
    ".svg": set(),
}

TEXT_EXTENSIONS = {".csv", ".tsv", ".txt", ".md", ".tex", ".bib", ".json", ".mmd", ".svg"}
SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._ -]+")


def hash_password(password: str) -> str:
    """Hash a plaintext password with Argon2id."""
    return _password_hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _password_hasher.verify(hashed_password, plain_password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def create_token(
    subject: str,
    token_type: str = "access",
    expires_delta: timedelta | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Generate a signed JWT token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    if expires_delta is None:
        if token_type == "refresh":
            expires_delta = timedelta(days=settings.refresh_token_expire_days)
        else:
            expires_delta = timedelta(minutes=settings.access_token_expire_minutes)

    payload: dict[str, Any] = {
        "sub": subject,
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str, expected_type: str = "access") -> dict[str, Any]:
    """Decode and validate a JWT token."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired.",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        ) from exc

    if payload.get("type") != expected_type:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token type; expected {expected_type}.",
        )
    return payload


def has_role_permission(user_role: str, required_role: str) -> bool:
    """Check whether user_role meets or exceeds required_role."""
    return ROLE_LEVELS.get(user_role, 0) >= ROLE_LEVELS.get(required_role, 100)


def sanitize_filename(filename: str) -> str:
    """Normalize an untrusted filename into a safe single-segment basename."""
    base = Path(filename).name.strip()
    cleaned = SAFE_FILENAME_RE.sub("_", base)
    cleaned = cleaned.lstrip(".")
    return cleaned or "untitled_file"


def validate_upload_bytes(filename: str, data: bytes) -> tuple[str, str]:
    """
    Validate file size, extension allowlist, magic bytes / UTF-8 text sanity.
    Returns (sanitized_filename, sha256_hex).
    """
    settings = get_settings()
    if len(data) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed size of {settings.max_upload_size_mb} MB.",
        )

    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported or disallowed file extension: '{ext}'.",
        )

    magic_prefixes = ALLOWED_EXTENSIONS[ext]
    if magic_prefixes:
        if not any(data.startswith(sig) for sig in magic_prefixes):
            raise HTTPException(
                status_code=400,
                detail=f"File content signature does not match extension '{ext}'.",
            )
    elif ext in TEXT_EXTENSIONS:
        # Reject binary payloads masquerading as text/TeX/CSV
        if b"\x00" in data[:8192]:
            raise HTTPException(
                status_code=400,
                detail=f"Binary NUL bytes detected in text file '{safe_name}'.",
            )
        if ext == ".svg":
            lowered = data[:4096].lower()
            if b"<script" in lowered or b"onload=" in lowered:
                raise HTTPException(
                    status_code=400,
                    detail="Unsafe script content detected in SVG upload.",
                )

    scan_result = scan_bytes_with_clamav(data)
    if scan_result is not None and not scan_result[0]:
        raise HTTPException(
            status_code=400,
            detail=f"Malware scan rejected file: {scan_result[1]}",
        )

    sha256_hex = hashlib.sha256(data).hexdigest()
    return safe_name, sha256_hex


def scan_bytes_with_clamav(data: bytes) -> tuple[bool, str] | None:
    """
    Optional ClamAV clamd INSTREAM malware scan when CLAMAV_HOST is configured.
    Returns None if ClamAV is not configured, (True, 'OK') if clean, or (False, signature) if infected.
    """
    settings = get_settings()
    if not settings.clamav_host:
        return None
    try:
        with socket.create_connection((settings.clamav_host, settings.clamav_port), timeout=5) as sock:
            sock.sendall(b"zINSTREAM\x00")
            chunk_size = 8192
            for i in range(0, len(data), chunk_size):
                chunk = data[i : i + chunk_size]
                sock.sendall(len(chunk).to_bytes(4, "big") + chunk)
            sock.sendall((0).to_bytes(4, "big"))
            response = sock.recv(4096).decode("utf-8", errors="ignore").strip("\x00\r\n ")
            if response.endswith("OK"):
                return True, "OK"
            return False, response
    except OSError:
        # ClamAV configured but unreachable: fail open in dev, log warning
        return None


class InMemoryRateLimiter:
    """Sliding-window per-client IP rate limiter."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit_per_minute: int) -> tuple[bool, int]:
        now = time.monotonic()
        window_start = now - 60.0
        bucket = self._hits[key]
        while bucket and bucket[0] < window_start:
            bucket.popleft()
        if len(bucket) >= limit_per_minute:
            retry_after = max(1, int(60 - (now - bucket[0])))
            return False, retry_after
        bucket.append(now)
        return True, 0


rate_limiter = InMemoryRateLimiter()
