"""Stage 5 API routes: Citation Manager (Module J) & Plagiarism/Similarity Checker (Module I)."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, record_activity, require_project_access
from app.core.security import sanitize_filename
from app.db.models import Document, KnowledgeChunk, Project, ReferenceItem, User
from app.db.session import get_db
from app.services import citation_engine, plagiarism_engine

router = APIRouter(tags=["Citations & Plagiarism"])


# ---------------------------------------------------------------------------
# MODULE J — CITATION MANAGER
# ---------------------------------------------------------------------------

class ReferenceCreate(BaseModel):
    project_id: str
    cite_key: str = Field(min_length=1, max_length=120)
    entry_type: str = "article"
    title: str = Field(min_length=1, max_length=500)
    authors: list[str] = Field(default_factory=list)
    year: int | None = None
    venue: str = ""
    doi: str = ""
    url: str = ""
    volume: str = ""
    issue: str = ""
    pages: str = ""
    abstract: str = ""


class DoiLookupRequest(BaseModel):
    doi: str
    project_id: str | None = None
    save: bool = False


class BibtexImportRequest(BaseModel):
    project_id: str
    bibtex: str = Field(min_length=5)


def _serialize_ref(r: ReferenceItem) -> dict[str, Any]:
    authors = json.loads(r.authors_json or "[]")
    ref_dict = {
        "id": r.id,
        "project_id": r.project_id,
        "cite_key": r.cite_key,
        "entry_type": r.entry_type,
        "title": r.title,
        "authors": authors,
        "year": r.year,
        "venue": r.venue,
        "doi": r.doi,
        "url": r.url,
        "volume": r.volume,
        "issue": r.issue,
        "pages": r.pages,
        "abstract": r.abstract,
        "bibtex": r.bibtex,
        "verification_status": r.verification_status,
        "source_provider": r.source_provider,
        "formatted": {
            "ieee": citation_engine.format_citation({"authors": authors, "title": r.title, "year": r.year, "venue": r.venue, "volume": r.volume, "issue": r.issue, "pages": r.pages, "doi": r.doi}, "ieee"),
            "apa7": citation_engine.format_citation({"authors": authors, "title": r.title, "year": r.year, "venue": r.venue, "volume": r.volume, "issue": r.issue, "pages": r.pages, "doi": r.doi}, "apa7"),
            "mla": citation_engine.format_citation({"authors": authors, "title": r.title, "year": r.year, "venue": r.venue, "volume": r.volume, "issue": r.issue, "pages": r.pages, "doi": r.doi}, "mla"),
            "chicago": citation_engine.format_citation({"authors": authors, "title": r.title, "year": r.year, "venue": r.venue, "volume": r.volume, "issue": r.issue, "pages": r.pages, "doi": r.doi}, "chicago"),
            "harvard": citation_engine.format_citation({"authors": authors, "title": r.title, "year": r.year, "venue": r.venue, "volume": r.volume, "issue": r.issue, "pages": r.pages, "doi": r.doi}, "harvard"),
        },
        "created_at": r.created_at.isoformat(),
    }
    return ref_dict


@router.get("/citations")
def list_references(
    project_id: str = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_project_access(project_id, current_user, db, required_role="viewer")
    refs = (
        db.query(ReferenceItem)
        .filter(ReferenceItem.project_id == project_id)
        .order_by(ReferenceItem.created_at.desc())
        .all()
    )
    serialized = [_serialize_ref(r) for r in refs]
    dups = citation_engine.detect_duplicate_references(serialized)
    return {"references": serialized, "duplicates": dups}


@router.post("/citations", status_code=status.HTTP_201_CREATED)
def create_reference(
    payload: ReferenceCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = require_project_access(payload.project_id, current_user, db, required_role="editor")
    bib = citation_engine.to_bibtex(payload.model_dump())
    ref = ReferenceItem(
        project_id=project.id,
        cite_key=payload.cite_key.strip(),
        entry_type=payload.entry_type,
        title=payload.title.strip(),
        authors_json=json.dumps(payload.authors),
        year=payload.year,
        venue=payload.venue,
        doi=payload.doi,
        url=payload.url,
        volume=payload.volume,
        issue=payload.issue,
        pages=payload.pages,
        abstract=payload.abstract,
        bibtex=bib,
        verification_status="manual_unverified",
        source_provider="manual",
        created_by=current_user.id,
    )
    db.add(ref)
    record_activity(
        db,
        workspace_id=project.workspace_id,
        user=current_user,
        action=f"Added citation '{ref.cite_key}'",
        target_type="citation",
        target_id=ref.id,
        project_id=project.id,
    )
    db.commit()
    db.refresh(ref)
    return _serialize_ref(ref)


@router.post("/citations/doi-lookup")
def doi_lookup_route(
    payload: DoiLookupRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        meta = citation_engine.lookup_doi_crossref(payload.doi)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Crossref DOI lookup unavailable: {exc}") from exc

    if payload.save and payload.project_id:
        project, _ = require_project_access(payload.project_id, current_user, db, required_role="editor")
        ref = ReferenceItem(
            project_id=project.id,
            cite_key=meta["cite_key"],
            entry_type=meta["entry_type"],
            title=meta["title"],
            authors_json=json.dumps(meta["authors"]),
            year=meta["year"],
            venue=meta["venue"],
            doi=meta["doi"],
            url=meta["url"],
            volume=meta["volume"],
            issue=meta["issue"],
            pages=meta["pages"],
            abstract=meta["abstract"],
            bibtex=meta["bibtex"],
            verification_status=meta["verification_status"],
            source_provider="crossref",
            created_by=current_user.id,
        )
        db.add(ref)
        db.commit()
        db.refresh(ref)
        return _serialize_ref(ref)
    return meta


@router.post("/citations/import-bibtex")
def import_bibtex_route(
    payload: BibtexImportRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = require_project_access(payload.project_id, current_user, db, required_role="editor")
    parsed = citation_engine.parse_bibtex(payload.bibtex)
    if not parsed:
        raise HTTPException(status_code=400, detail="No valid BibTeX entries found.")
    created = []
    for item in parsed:
        ref = ReferenceItem(
            project_id=project.id,
            cite_key=item["cite_key"],
            entry_type=item["entry_type"],
            title=item["title"] or item["cite_key"],
            authors_json=json.dumps(item["authors"]),
            year=item["year"],
            venue=item["venue"],
            doi=item["doi"],
            url=item["url"],
            volume=item["volume"],
            issue=item["issue"],
            pages=item["pages"],
            abstract=item["abstract"],
            bibtex=item["bibtex"],
            verification_status="imported_bibtex",
            source_provider="bibtex",
            created_by=current_user.id,
        )
        db.add(ref)
        db.flush()
        created.append(_serialize_ref(ref))
    db.commit()
    return {"imported_count": len(created), "references": created}


@router.get("/citations/export-bibtex")
def export_bibtex_route(
    project_id: str = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_project_access(project_id, current_user, db, required_role="viewer")
    refs = db.query(ReferenceItem).filter(ReferenceItem.project_id == project_id).all()
    content = "\n\n".join(r.bibtex for r in refs if r.bibtex)
    return Response(
        content=content.encode("utf-8"),
        media_type="application/x-bibtex",
        headers={"Content-Disposition": 'attachment; filename="references.bib"'},
    )


@router.delete("/citations/{ref_id}")
def delete_reference(
    ref_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ref = db.get(ReferenceItem, ref_id)
    if not ref:
        raise HTTPException(status_code=404, detail="Reference not found.")
    require_project_access(ref.project_id, current_user, db, required_role="editor")
    db.delete(ref)
    db.commit()
    return {"status": "deleted"}


# ---------------------------------------------------------------------------
# MODULE I — PLAGIARISM & SIMILARITY CHECKER
# ---------------------------------------------------------------------------

class SimilarityCheckRequest(BaseModel):
    project_id: str | None = None
    title: str = "Manuscript Similarity Check"
    text: str = Field(min_length=20)
    additional_corpus_texts: list[dict[str, str]] = Field(default_factory=list)
    check_open_academic_index: bool = False
    threshold: float = Field(default=0.45, ge=0.2, le=0.95)


@router.post("/plagiarism/check")
def check_plagiarism_route(
    payload: SimilarityCheckRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    internal_sources: list[dict[str, str]] = list(payload.additional_corpus_texts)
    if payload.project_id:
        require_project_access(payload.project_id, current_user, db, required_role="viewer")
        docs = (
            db.query(Document)
            .filter(Document.project_id == payload.project_id, Document.is_deleted.is_(False))
            .all()
        )
        for d in docs:
            if d.content_text.strip():
                internal_sources.append({"id": d.id, "title": d.title, "text": d.content_text})

    return plagiarism_engine.analyze_similarity(
        target_text=payload.text,
        internal_sources=internal_sources,
        check_open_academic_index=payload.check_open_academic_index,
        threshold=payload.threshold,
    )


@router.post("/plagiarism/report-pdf")
def plagiarism_report_pdf_route(
    payload: SimilarityCheckRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = check_plagiarism_route(payload, current_user, db)
    pdf_bytes = plagiarism_engine.build_originality_report_pdf(payload.title, report)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{sanitize_filename(payload.title)}_originality.pdf"'
        },
    )
