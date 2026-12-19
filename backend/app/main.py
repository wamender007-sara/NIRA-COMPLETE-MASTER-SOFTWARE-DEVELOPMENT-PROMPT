"""NIRA FastAPI Application Entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    ai,
    auth,
    citations_plagiarism,
    documents_studio,
    knowledge_datalab_diagrams,
    latex,
    workspaces,
)
from app.core.config import get_settings
from app.core.logging_config import configure_logging
from app.core.security import rate_limiter
from app.db.session import init_db

logger = configure_logging()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    settings.ensure_local_dirs()
    init_db()
    logger.info("NIRA backend started in %s edition (%s storage)", settings.nira_edition, settings.storage_backend)
    yield
    logger.info("NIRA backend shutting down")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="NIRA — Neural Intelligence for Research & Academia",
        version="1.0.0",
        description="Unified full-stack research, document engineering, LaTeX, citation, and data laboratory API.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def rate_limit_and_security_headers(request: Request, call_next):
        client_ip = request.client.host if request.client else "unknown"
        allowed, retry_after = rate_limiter.check(
            client_ip, settings.rate_limit_requests_per_minute
        )
        if not allowed:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Rate limit exceeded. Please retry shortly."},
                headers={"Retry-After": str(retry_after)},
            )

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.get("/health", tags=["System"])
    def health_check():
        return {
            "status": "ok",
            "service": "nira-backend",
            "edition": settings.nira_edition,
            "storage_backend": settings.storage_backend,
        }

    prefix = settings.api_v1_prefix
    app.include_router(auth.router, prefix=prefix)
    app.include_router(workspaces.router, prefix=prefix)
    app.include_router(documents_studio.router, prefix=prefix)
    app.include_router(latex.router, prefix=prefix)
    app.include_router(ai.router, prefix=prefix)
    app.include_router(citations_plagiarism.router, prefix=prefix)
    app.include_router(knowledge_datalab_diagrams.router, prefix=prefix)
    return app


app = create_app()
