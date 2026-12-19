"""Stage 6 API routes: Knowledge Base (Module K), Data Laboratory (Module L), Diagrams (Module M)."""

from __future__ import annotations

import base64
import json
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, record_activity, require_project_access
from app.core.security import sanitize_filename, validate_upload_bytes
from app.core.storage import get_storage
from app.db.models import (
    Document,
    KnowledgeChunk,
    KnowledgeCollection,
    ResearchNote,
    User,
)
from app.db.session import get_db
from app.services import (
    data_lab,
    diagram_engine,
    docx_engine,
    knowledge_base,
    pdf_engine,
    research_assistant,
)

router = APIRouter(tags=["Knowledge Base, Data Lab & Diagrams"])


# ---------------------------------------------------------------------------
# MODULE K — RESEARCH KNOWLEDGE BASE
# ---------------------------------------------------------------------------

class CollectionCreate(BaseModel):
    project_id: str
    name: str = Field(min_length=2, max_length=200)
    description: str = ""


class KnowledgeSearchRequest(BaseModel):
    collection_id: str
    query: str = Field(min_length=2)
    top_k: int = Field(default=6, ge=1, le=20)
    ask_ai: bool = True
    preferred_provider: str | None = None


class NoteCreate(BaseModel):
    collection_id: str
    project_id: str
    title: str = Field(min_length=1, max_length=240)
    content_markdown: str = ""
    linked_document_ids: list[str] = Field(default_factory=list)


@router.get("/knowledge/collections")
def list_collections(
    project_id: str = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_project_access(project_id, current_user, db, required_role="viewer")
    cols = (
        db.query(KnowledgeCollection)
        .filter(KnowledgeCollection.project_id == project_id)
        .order_by(KnowledgeCollection.created_at.desc())
        .all()
    )
    out = []
    for c in cols:
        chunk_count = db.query(KnowledgeChunk).filter(KnowledgeChunk.collection_id == c.id).count()
        note_count = db.query(ResearchNote).filter(ResearchNote.collection_id == c.id).count()
        out.append(
            {
                "id": c.id,
                "project_id": c.project_id,
                "name": c.name,
                "description": c.description,
                "chunk_count": chunk_count,
                "note_count": note_count,
                "created_at": c.created_at.isoformat(),
            }
        )
    return out


@router.post("/knowledge/collections", status_code=status.HTTP_201_CREATED)
def create_collection(
    payload: CollectionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = require_project_access(payload.project_id, current_user, db, required_role="editor")
    col = KnowledgeCollection(
        project_id=project.id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        created_by=current_user.id,
    )
    db.add(col)
    db.commit()
    db.refresh(col)
    return {"id": col.id, "project_id": col.project_id, "name": col.name, "description": col.description}


@router.post("/knowledge/collections/{collection_id}/index-document/{document_id}")
def index_document_in_collection(
    collection_id: str,
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    col = db.get(KnowledgeCollection, collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found.")
    project, _ = require_project_access(col.project_id, current_user, db, required_role="editor")

    doc = db.get(Document, document_id)
    if not doc or doc.is_deleted:
        raise HTTPException(status_code=404, detail="Document not found.")

    storage = get_storage()
    pages: list[dict[str, Any]] = []
    if doc.doc_type == "pdf" and doc.storage_key and storage.exists(doc.storage_key):
        info = pdf_engine.inspect_pdf(storage.read_bytes(doc.storage_key))
        pages = info["pages"]
    elif doc.doc_type == "word" and doc.storage_key and storage.exists(doc.storage_key):
        parsed = docx_engine.parse_docx(storage.read_bytes(doc.storage_key))
        pages = [{"page_number": 1, "text": parsed["text"]}]
    else:
        pages = [{"page_number": 1, "text": doc.content_text}]

    # Replace any existing chunks for this document in this collection
    db.query(KnowledgeChunk).filter(
        KnowledgeChunk.collection_id == collection_id,
        KnowledgeChunk.document_id == document_id,
    ).delete()

    chunks = knowledge_base.chunk_pages(pages)
    for ch in chunks:
        emb = knowledge_base.compute_embedding(ch["content_text"])
        db.add(
            KnowledgeChunk(
                collection_id=collection_id,
                document_id=doc.id,
                document_title=doc.title,
                page_number=ch["page_number"],
                chunk_index=ch["chunk_index"],
                content_text=ch["content_text"],
                embedding_json=json.dumps(emb),
            )
        )
    record_activity(
        db,
        workspace_id=project.workspace_id,
        user=current_user,
        action=f"Indexed '{doc.title}' into Knowledge Base '{col.name}'",
        target_type="knowledge",
        target_id=col.id,
        project_id=project.id,
    )
    db.commit()
    return {"collection_id": collection_id, "document_id": document_id, "chunks_indexed": len(chunks)}


@router.post("/knowledge/search")
def search_knowledge_base(
    payload: KnowledgeSearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    col = db.get(KnowledgeCollection, payload.collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found.")
    require_project_access(col.project_id, current_user, db, required_role="viewer")

    q_emb = knowledge_base.compute_embedding(payload.query)
    chunks = db.query(KnowledgeChunk).filter(KnowledgeChunk.collection_id == col.id).all()
    scored = []
    for ch in chunks:
        emb = json.loads(ch.embedding_json or "[]")
        sim = knowledge_base.cosine_similarity(q_emb, emb)
        scored.append((sim, ch))
    scored.sort(key=lambda item: item[0], reverse=True)

    top_hits = [
        {
            "chunk_id": ch.id,
            "document_id": ch.document_id,
            "title": ch.document_title,
            "page_number": ch.page_number,
            "text": ch.content_text,
            "score": round(sim, 4),
        }
        for sim, ch in scored[: payload.top_k]
    ]

    ai_answer = None
    if payload.ask_ai and top_hits:
        res = research_assistant.run_research_assistant(
            task="source_chat",
            prompt=payload.query,
            source_passages=[
                {
                    "doc_id": h["document_id"],
                    "title": h["title"],
                    "page_number": h["page_number"],
                    "text": h["text"],
                }
                for h in top_hits
            ],
            preferred_provider=payload.preferred_provider,
        )
        ai_answer = res

    return {"hits": top_hits, "answer": ai_answer}


@router.get("/knowledge/collections/{collection_id}/notes")
def list_notes(
    collection_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    col = db.get(KnowledgeCollection, collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found.")
    require_project_access(col.project_id, current_user, db, required_role="viewer")
    notes = db.query(ResearchNote).filter(ResearchNote.collection_id == collection_id).all()
    return [
        {
            "id": n.id,
            "title": n.title,
            "content_markdown": n.content_markdown,
            "linked_document_ids": json.loads(n.linked_document_ids_json or "[]"),
            "updated_at": n.updated_at.isoformat(),
        }
        for n in notes
    ]


@router.post("/knowledge/notes", status_code=status.HTTP_201_CREATED)
def create_note(
    payload: NoteCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_project_access(payload.project_id, current_user, db, required_role="editor")
    note = ResearchNote(
        collection_id=payload.collection_id,
        project_id=payload.project_id,
        title=payload.title.strip(),
        content_markdown=payload.content_markdown,
        linked_document_ids_json=json.dumps(payload.linked_document_ids),
        created_by=current_user.id,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return {"id": note.id, "title": note.title, "content_markdown": note.content_markdown}


# ---------------------------------------------------------------------------
# MODULE L — SCIENTIFIC DATA LABORATORY
# ---------------------------------------------------------------------------

@router.post("/datalab/analyze")
async def analyze_dataset_route(
    operations: str = Form(default=""),
    chart_type: str = Form(default="histogram"),
    x_col: str = Form(default=""),
    y_col: str = Form(default=""),
    ask_ai: bool = Form(default=True),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    raw = await file.read()
    safe_name, _ = validate_upload_bytes(file.filename or "dataset.csv", raw)
    df = data_lab.load_dataframe(raw, safe_name)

    cleaning_log: list[str] = []
    ops = [o.strip() for o in operations.split(",") if o.strip()]
    if ops:
        df, cleaning_log = data_lab.clean_dataframe(df, ops)

    eda = data_lab.run_eda(df)
    chart = None
    try:
        chart = data_lab.generate_scientific_chart(
            df,
            chart_type=chart_type,
            x_col=x_col or None,
            y_col=y_col or None,
        )
    except Exception:
        chart = None

    ai_summary = data_lab.explain_eda_with_ai(eda) if ask_ai else None
    return {
        "filename": safe_name,
        "cleaning_log": cleaning_log,
        "eda": eda,
        "chart": chart,
        "ai_explanation": ai_summary,
    }


@router.post("/datalab/report-pdf")
async def datalab_report_pdf_route(
    title: str = Form(default="Scientific Data Analysis"),
    chart_type: str = Form(default="histogram"),
    x_col: str = Form(default=""),
    y_col: str = Form(default=""),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    raw = await file.read()
    safe_name, _ = validate_upload_bytes(file.filename or "dataset.csv", raw)
    df = data_lab.load_dataframe(raw, safe_name)
    eda = data_lab.run_eda(df)

    chart_png = None
    try:
        chart = data_lab.generate_scientific_chart(df, chart_type=chart_type, x_col=x_col or None, y_col=y_col or None)
        chart_png = base64.b64decode(chart["image_base64"])
    except Exception:
        pass

    pdf_bytes = data_lab.build_statistical_report_pdf(title, eda, chart_png=chart_png)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{sanitize_filename(title)}_stats.pdf"'},
    )


# ---------------------------------------------------------------------------
# MODULE M — AI DIAGRAM GENERATOR
# ---------------------------------------------------------------------------

class DiagramGenerateRequest(BaseModel):
    diagram_type: str = "flowchart"
    prompt: str = Field(min_length=3, max_length=6000)
    preferred_provider: str | None = None


@router.get("/diagrams/types")
def list_diagram_types(current_user: User = Depends(get_current_user)):
    return {
        "types": diagram_engine.DIAGRAM_TYPES,
        "starters": diagram_engine.STARTER_DIAGRAMS,
    }


@router.post("/diagrams/generate")
def generate_diagram_route(
    payload: DiagramGenerateRequest,
    current_user: User = Depends(get_current_user),
):
    return diagram_engine.generate_diagram(
        diagram_type=payload.diagram_type,
        prompt=payload.prompt,
        preferred_provider=payload.preferred_provider,
    )
