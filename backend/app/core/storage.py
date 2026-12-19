"""Storage backend abstraction supporting Local Filesystem and S3/MinIO Object Storage."""

from __future__ import annotations

import shutil
import zipfile
from abc import ABC, abstractmethod
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from app.core.config import get_settings


class StorageBackend(ABC):
    """Unified file storage interface shared across Local and Cloud editions."""

    @abstractmethod
    def save_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        """Persist raw bytes under storage key and return the canonical key."""

    @abstractmethod
    def read_bytes(self, key: str) -> bytes:
        """Read raw bytes for a storage key."""

    @abstractmethod
    def exists(self, key: str) -> bool:
        """Check whether key exists."""

    @abstractmethod
    def delete(self, key: str) -> None:
        """Permanently delete a stored object."""

    @abstractmethod
    def total_usage_bytes(self, prefix: str = "") -> int:
        """Compute total storage bytes under prefix."""


class LocalStorageBackend(StorageBackend):
    """Path-confined local filesystem storage for Local Edition."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve_safe(self, key: str) -> Path:
        clean_key = key.replace("\\", "/").lstrip("/")
        candidate = (self.root / clean_key).resolve()
        if candidate != self.root and self.root not in candidate.parents:
            raise ValueError(f"Path traversal blocked for storage key: {key}")
        return candidate

    def save_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        target = self._resolve_safe(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return key.replace("\\", "/").lstrip("/")

    def read_bytes(self, key: str) -> bytes:
        target = self._resolve_safe(key)
        if not target.is_file():
            raise FileNotFoundError(f"Stored file not found: {key}")
        return target.read_bytes()

    def exists(self, key: str) -> bool:
        target = self._resolve_safe(key)
        return target.is_file()

    def delete(self, key: str) -> None:
        target = self._resolve_safe(key)
        if target.is_file():
            target.unlink()

    def total_usage_bytes(self, prefix: str = "") -> int:
        base = self._resolve_safe(prefix) if prefix else self.root
        if not base.exists():
            return 0
        if base.is_file():
            return base.stat().st_size
        return sum(p.stat().st_size for p in base.rglob("*") if p.is_file())

    def create_backup_archive(self) -> bytes:
        """Create a full ZIP backup of local storage files."""
        buf = BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for path in self.root.rglob("*"):
                if path.is_file():
                    rel = path.relative_to(self.root).as_posix()
                    zf.write(path, arcname=rel)
        return buf.getvalue()

    def restore_backup_archive(self, archive_bytes: bytes) -> int:
        """Safely restore files from a backup ZIP archive with path traversal validation."""
        count = 0
        with zipfile.ZipFile(BytesIO(archive_bytes), "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                target = self._resolve_safe(info.filename)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(zf.read(info.filename))
                count += 1
        return count


class S3StorageBackend(StorageBackend):
    """S3 / MinIO / GCS-compatible object storage backend for Cloud Edition."""

    def __init__(
        self,
        bucket: str,
        region: str,
        endpoint_url: str = "",
        access_key_id: str = "",
        secret_access_key: str = "",
    ) -> None:
        import boto3

        self.bucket = bucket
        kwargs: dict = {"region_name": region}
        if endpoint_url:
            kwargs["endpoint_url"] = endpoint_url
        if access_key_id and secret_access_key:
            kwargs["aws_access_key_id"] = access_key_id
            kwargs["aws_secret_access_key"] = secret_access_key
        self.client = boto3.client("s3", **kwargs)

    def save_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        clean_key = key.lstrip("/")
        self.client.put_object(
            Bucket=self.bucket,
            Key=clean_key,
            Body=data,
            ContentType=content_type,
        )
        return clean_key

    def read_bytes(self, key: str) -> bytes:
        clean_key = key.lstrip("/")
        resp = self.client.get_object(Bucket=self.bucket, Key=clean_key)
        return resp["Body"].read()

    def exists(self, key: str) -> bool:
        from botocore.exceptions import ClientError

        try:
            self.client.head_object(Bucket=self.bucket, Key=key.lstrip("/"))
            return True
        except ClientError:
            return False

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=key.lstrip("/"))

    def total_usage_bytes(self, prefix: str = "") -> int:
        paginator = self.client.get_paginator("list_objects_v2")
        total = 0
        for page in paginator.paginate(Bucket=self.bucket, Prefix=prefix.lstrip("/")):
            for obj in page.get("Contents", []):
                total += int(obj.get("Size", 0))
        return total


def build_storage_key(workspace_id: str, project_id: str, filename: str) -> str:
    """Create a collision-free object key scoped to workspace and project."""
    return f"workspaces/{workspace_id}/projects/{project_id}/{uuid4().hex}_{filename}"


def get_storage() -> StorageBackend:
    """Factory returning the configured StorageBackend."""
    settings = get_settings()
    if settings.storage_backend == "s3":
        return S3StorageBackend(
            bucket=settings.s3_bucket,
            region=settings.s3_region,
            endpoint_url=settings.s3_endpoint_url,
            access_key_id=settings.s3_access_key_id,
            secret_access_key=settings.s3_secret_access_key,
        )
    return LocalStorageBackend(settings.local_storage_root)
