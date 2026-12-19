"""Stage 4 AI routes: Provider status, Research Assistant (Module A), AI Humanizer (Module H)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_project_access
from app.db.models import Document, KnowledgeChunk, User
from app.db.session import get_db
from app.services import ai_provider, humanizer, pdf_engine, research_assistant

router = APIRouter(prefix="/ai", tags=["AI Research Assistant & Humanizer"])


class ResearchAssistRequest(BaseModel):
    project_id: str | None = None
    task: str = "source_chat"
    prompt: str = Field(min_length=2, max_length=12000)
    document_ids: list[str] = Field(default_factory=list)
    extra_context: str = ""
    preferred_provider: str | None = None


class HumanizeRequest(BaseModel):
    text: str = Field(min_length=5, max_length=30000)
    mode: str = "academic"
    preferred_provider: str | None = None


@router.get("/providers")
def get_ai_providers(current_user: User = Depends(get_current_user)):
    return ai_provider.check_provider_availability()


@router.get("/research/tasks")
def list_research_tasks(current_user: User = Depends(get_current_user)):
    return research_assistant.RESEARCH_TASKS


@router.post("/research")
def research_assist_route(
    payload: ResearchAssistRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    passages: list[dict[str, Any]] = []
    if payload.project_id:
        require_project_access(payload.project_id, current_user, db, required_role="viewer")

    if payload.document_ids:
        from app.core.storage import get_storage

        storage = get_storage()
        for doc_id in payload.document_ids:
            doc = db.get(Document, doc_id)
            if not doc or doc.is_deleted:
                continue
            require_project_access(doc.project_id, current_user, db, required_role="viewer")
            if doc.doc_type == "pdf" and doc.storage_key and storage.exists(doc.storage_key):
                info = pdf_engine.inspect_pdf(storage.read_bytes(doc.storage_key))
                for p in info["pages"]:
                    if p["text"].strip():
                        passages.append(
                            {
                                "doc_id": doc.id,
                                "title": doc.title,
                                "page_number": p["page_number"],
                                "text": p["text"],
                            }
                        )
            elif doc.content_text.strip():
                passages.append(
                    {
                        "doc_id": doc.id,
                        "title": doc.title,
                        "page_number": 1,
                        "text": doc.content_text,
                    }
                )

    if payload.extra_context.strip():
        passages.append(
            {
                "doc_id": "inline",
                "title": "Provided Context",
                "page_number": 1,
                "text": payload.extra_context.strip(),
            }
        )

    res = research_assistant.run_research_assistant(
        task=payload.task,
        prompt=payload.prompt,
        source_passages=passages,
        preferred_provider=payload.preferred_provider,
    )

    current_user.ai_usage_tokens += int(res.get("estimated_tokens", 0))
    current_user.ai_requests_count += 1
    db.commit()
    return res


@router.get("/humanizer/modes")
def list_humanizer_modes(current_user: User = Depends(get_current_user)):
    return humanizer.HUMANIZER_MODES


@router.post("/humanizer")
def humanize_route(
    payload: HumanizeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    res = humanizer.humanize_text(
        text=payload.text,
        mode=payload.mode,
        preferred_provider=payload.preferred_provider,
    )
    current_user.ai_usage_tokens += int(res.get("estimated_tokens", 0))
    current_user.ai_requests_count += 1
    db.commit()
    return res
