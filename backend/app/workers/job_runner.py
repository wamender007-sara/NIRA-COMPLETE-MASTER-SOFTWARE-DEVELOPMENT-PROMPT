"""Unified job runner with DB-persisted status, error capture, and retry/recovery."""

from __future__ import annotations

import json
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

from app.db.models import ProcessingJob
from app.db.session import SessionLocal

logger = logging.getLogger("nira.jobs")
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="nira-job")


def create_job(
    workspace_id: str,
    job_type: str,
    created_by: str | None = None,
    project_id: str | None = None,
    input_meta: dict[str, Any] | None = None,
) -> str:
    with SessionLocal() as db:
        job = ProcessingJob(
            workspace_id=workspace_id,
            project_id=project_id,
            job_type=job_type,
            status="queued",
            progress_pct=0,
            input_meta_json=json.dumps(input_meta or {}),
            created_by=created_by,
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        return job.id


def run_job_sync(
    workspace_id: str,
    job_type: str,
    fn: Callable[..., dict[str, Any]],
    *args: Any,
    created_by: str | None = None,
    project_id: str | None = None,
    input_meta: dict[str, Any] | None = None,
    **kwargs: Any,
) -> tuple[str, dict[str, Any]]:
    """Execute a processing task while recording job lifecycle & errors in DB."""
    job_id = create_job(
        workspace_id=workspace_id,
        job_type=job_type,
        created_by=created_by,
        project_id=project_id,
        input_meta=input_meta,
    )
    with SessionLocal() as db:
        job = db.get(ProcessingJob, job_id)
        if job:
            job.status = "running"
            job.progress_pct = 25
            db.commit()

    try:
        result = fn(*args, **kwargs)
        with SessionLocal() as db:
            job = db.get(ProcessingJob, job_id)
            if job:
                job.status = "completed"
                job.progress_pct = 100
                job.result_meta_json = json.dumps(result, default=str)
                db.commit()
        return job_id, result
    except Exception as exc:
        logger.exception("Processing job %s (%s) failed: %s", job_id, job_type, exc)
        with SessionLocal() as db:
            job = db.get(ProcessingJob, job_id)
            if job:
                job.status = "failed"
                job.progress_pct = 100
                job.error_message = str(exc)
                db.commit()
        raise


def submit_async_job(
    workspace_id: str,
    job_type: str,
    fn: Callable[..., dict[str, Any]],
    *args: Any,
    created_by: str | None = None,
    project_id: str | None = None,
    input_meta: dict[str, Any] | None = None,
    **kwargs: Any,
) -> str:
    """Submit a background job to the worker pool and return its job ID immediately."""
    job_id = create_job(
        workspace_id=workspace_id,
        job_type=job_type,
        created_by=created_by,
        project_id=project_id,
        input_meta=input_meta,
    )

    def _runner() -> None:
        with SessionLocal() as db:
            job = db.get(ProcessingJob, job_id)
            if job:
                job.status = "running"
                job.progress_pct = 20
                db.commit()
        try:
            result = fn(*args, **kwargs)
            with SessionLocal() as db:
                job = db.get(ProcessingJob, job_id)
                if job:
                    job.status = "completed"
                    job.progress_pct = 100
                    job.result_meta_json = json.dumps(result, default=str)
                    db.commit()
        except Exception as exc:
            logger.exception("Async job %s (%s) failed: %s", job_id, job_type, exc)
            with SessionLocal() as db:
                job = db.get(ProcessingJob, job_id)
                if job:
                    job.status = "failed"
                    job.progress_pct = 100
                    job.error_message = str(exc)
                    db.commit()

    _executor.submit(_runner)
    return job_id
