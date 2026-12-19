"""Module F — ZIP Project Manager (Safe Packaging, Extraction, Bomb & Traversal Protection)."""

from __future__ import annotations

import stat
import zipfile
from io import BytesIO
from pathlib import PurePosixPath
from typing import Any

MAX_ZIP_FILES = 500
MAX_UNCOMPRESSED_BYTES = 200 * 1024 * 1024  # 200 MB
MAX_COMPRESSION_RATIO = 100.0


class UnsafeArchiveError(ValueError):
    """Raised when an archive violates path traversal, symlink, or ZIP bomb checks."""


def _validate_archive_member_path(raw_name: str) -> str:
    normalized = raw_name.replace("\\", "/")
    if not normalized or normalized.startswith("/") or ":" in normalized.split("/")[0]:
        raise UnsafeArchiveError(f"Unsafe absolute or drive-qualified path in archive: {raw_name}")
    parts = PurePosixPath(normalized).parts
    if any(p in {"..", "."} and p == ".." for p in parts):
        raise UnsafeArchiveError(f"Path traversal ('..') blocked in archive: {raw_name}")
    return normalized


def inspect_and_validate_zip(zip_bytes: bytes) -> dict[str, Any]:
    """Validate ZIP archive for path traversal, symlinks, file count, and ZIP bomb ratios."""
    entries: list[dict[str, Any]] = []
    total_uncompressed = 0
    total_compressed = 0

    try:
        zf = zipfile.ZipFile(BytesIO(zip_bytes), "r")
    except zipfile.BadZipFile as exc:
        raise UnsafeArchiveError("Invalid or corrupted ZIP archive.") from exc

    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_ZIP_FILES:
            raise UnsafeArchiveError(f"Archive exceeds maximum file limit ({MAX_ZIP_FILES}).")

        for info in infos:
            safe_path = _validate_archive_member_path(info.filename)
            unix_mode = (info.external_attr >> 16) & 0o170000
            if unix_mode == stat.S_IFLNK:
                raise UnsafeArchiveError(f"Symbolic link rejected in archive: {safe_path}")

            total_uncompressed += info.file_size
            total_compressed += max(info.compress_size, 1)

            if total_uncompressed > MAX_UNCOMPRESSED_BYTES:
                raise UnsafeArchiveError("Archive uncompressed size exceeds safety threshold (ZIP bomb guard).")

            ratio = info.file_size / max(info.compress_size, 1)
            if info.file_size > 1024 * 1024 and ratio > MAX_COMPRESSION_RATIO:
                raise UnsafeArchiveError(
                    f"Suspicious compression ratio ({ratio:.1f}x) detected for '{safe_path}'."
                )

            entries.append(
                {
                    "path": safe_path,
                    "is_dir": info.is_dir(),
                    "file_size": info.file_size,
                    "compress_size": info.compress_size,
                }
            )

    return {
        "valid": True,
        "entry_count": len(entries),
        "total_uncompressed_bytes": total_uncompressed,
        "total_compressed_bytes": total_compressed,
        "entries": entries,
    }


def extract_zip_safe(zip_bytes: bytes) -> list[dict[str, Any]]:
    """Safely validate and extract files from a ZIP archive into memory with previews."""
    validation = inspect_and_validate_zip(zip_bytes)
    extracted: list[dict[str, Any]] = []
    text_exts = {".txt", ".md", ".tex", ".bib", ".csv", ".json", ".py", ".ts", ".tsx", ".mmd", ".yaml", ".yml"}

    with zipfile.ZipFile(BytesIO(zip_bytes), "r") as zf:
        for item in validation["entries"]:
            if item["is_dir"]:
                continue
            raw = zf.read(item["path"])
            ext = "." + item["path"].rsplit(".", 1)[-1].lower() if "." in item["path"] else ""
            preview = None
            if ext in text_exts:
                preview = raw.decode("utf-8", errors="replace")[:4000]
            extracted.append(
                {
                    "path": item["path"],
                    "size_bytes": len(raw),
                    "preview": preview,
                    "data": raw,
                }
            )
    return extracted


def create_zip_from_files(files: list[tuple[str, bytes]]) -> bytes:
    """Create a compressed ZIP archive from validated (relative_path, bytes) pairs."""
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel_path, data in files:
            safe_path = _validate_archive_member_path(rel_path)
            zf.writestr(safe_path, data)
    return buf.getvalue()
