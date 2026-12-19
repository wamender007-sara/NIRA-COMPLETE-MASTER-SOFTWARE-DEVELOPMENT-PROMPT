"""Workspaces, Projects, Folders, Documents, Versions, Comments, Overview & Backup routes."""

from __future__ import annotations

import json
import re
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.api.deps import (
    get_current_user,
    record_activity,
    record_audit,
    require_project_access,
    require_workspace_access,
)
from app.core.config import get_settings
from app.core.security import ROLE_LEVELS, validate_upload_bytes
from app.core.storage import LocalStorageBackend, build_storage_key, get_storage
from app.db.models import (
    ActivityLog,
    Comment,
    Document,
    DocumentVersion,
    Folder,
    ProcessingJob,
    Project,
    User,
    Workspace,
    WorkspaceMember,
)
from app.db.session import get_db

router = APIRouter(tags=["Workspaces & Documents"])


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    retention_days: int = Field(default=365, ge=1, le=3650)


class MemberInvite(BaseModel):
    email: EmailStr
    role: str = Field(default="editor", pattern="^(viewer|editor|admin)$")


class MemberRoleUpdate(BaseModel):
    role: str = Field(pattern="^(viewer|editor|admin)$")


class ProjectCreate(BaseModel):
    workspace_id: str
    name: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=2000)


class FolderCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    parent_id: str | None = None


class DocumentCreate(BaseModel):
    project_id: str
    folder_id: str | None = None
    title: str = Field(min_length=1, max_length=240)
    doc_type: str = Field(
        default="word",
        pattern="^(pdf|word|excel|pptx|latex|zip|diagram|note|dataset)$",
    )
    filename: str | None = None
    content_json: dict | list | None = None
    content_text: str = ""


class DocumentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    folder_id: str | None = None
    content_json: dict | list | None = None
    content_text: str | None = None
    version_summary: str = Field(default="Autosave snapshot", max_length=240)
    create_version: bool = True


class CommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=4000)
    anchor: dict | None = None


def _serialize_doc(doc: Document) -> dict:
    return {
        "id": doc.id,
        "project_id": doc.project_id,
        "folder_id": doc.folder_id,
        "title": doc.title,
        "doc_type": doc.doc_type,
        "filename": doc.filename,
        "mime_type": doc.mime_type,
        "storage_key": doc.storage_key,
        "size_bytes": doc.size_bytes,
        "sha256": doc.sha256,
        "content_json": json.loads(doc.content_json or "{}"),
        "content_text": doc.content_text,
        "version": doc.version,
        "created_at": doc.created_at.isoformat(),
        "updated_at": doc.updated_at.isoformat(),
    }


@router.get("/workspaces")
def list_workspaces(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    memberships = db.query(WorkspaceMember).filter(WorkspaceMember.user_id == current_user.id).all()
    out = []
    for m in memberships:
        ws = db.get(Workspace, m.workspace_id)
        if ws:
            out.append(
                {
                    "id": ws.id,
                    "name": ws.name,
                    "slug": ws.slug,
                    "role": m.role,
                    "retention_days": ws.retention_days,
                    "created_at": ws.created_at.isoformat(),
                }
            )
    return out


@router.post("/workspaces", status_code=status.HTTP_201_CREATED)
def create_workspace(
    payload: WorkspaceCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    slug = re.sub(r"[^a-z0-9]+", "-", payload.name.lower()).strip("-") or "workspace"
    ws = Workspace(
        name=payload.name.strip(),
        slug=f"{slug}-{uuid4().hex[:6]}",
        owner_id=current_user.id,
        retention_days=payload.retention_days,
    )
    db.add(ws)
    db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=current_user.id, role="owner"))
    db.commit()
    return {"id": ws.id, "name": ws.name, "slug": ws.slug, "role": "owner"}


@router.get("/workspaces/{workspace_id}/overview")
def workspace_overview(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(workspace_id, current_user, db, required_role="viewer")
    projects = (
        db.query(Project)
        .filter(Project.workspace_id == workspace_id)
        .order_by(Project.updated_at.desc())
        .all()
    )
    project_ids = [p.id for p in projects]
    docs = (
        db.query(Document)
        .filter(Document.project_id.in_(project_ids), Document.is_deleted.is_(False))
        .order_by(Document.updated_at.desc())
        .limit(12)
        .all()
        if project_ids
        else []
    )
    all_docs_count = (
        db.query(Document)
        .filter(Document.project_id.in_(project_ids), Document.is_deleted.is_(False))
        .count()
        if project_ids
        else 0
    )
    total_bytes = sum(
        d.size_bytes
        for d in (
            db.query(Document)
            .filter(Document.project_id.in_(project_ids), Document.is_deleted.is_(False))
            .all()
            if project_ids
            else []
        )
    )
    activities = (
        db.query(ActivityLog)
        .filter(ActivityLog.workspace_id == workspace_id)
        .order_by(ActivityLog.created_at.desc())
        .limit(15)
        .all()
    )
    jobs = (
        db.query(ProcessingJob)
        .filter(ProcessingJob.workspace_id == workspace_id)
        .order_by(ProcessingJob.created_at.desc())
        .limit(10)
        .all()
    )
    settings = get_settings()
    return {
        "edition": settings.nira_edition,
        "storage_backend": settings.storage_backend,
        "stats": {
            "projects_count": len(projects),
            "documents_count": all_docs_count,
            "storage_used_bytes": total_bytes,
            "ai_usage_tokens": current_user.ai_usage_tokens,
            "ai_requests_count": current_user.ai_requests_count,
        },
        "recent_projects": [
            {
                "id": p.id,
                "name": p.name,
                "description": p.description,
                "status": p.status,
                "updated_at": p.updated_at.isoformat(),
            }
            for p in projects[:6]
        ],
        "recent_documents": [_serialize_doc(d) for d in docs],
        "recent_activity": [
            {
                "id": a.id,
                "user_name": a.user_name,
                "action": a.action,
                "target_type": a.target_type,
                "target_id": a.target_id,
                "created_at": a.created_at.isoformat(),
            }
            for a in activities
        ],
        "processing_jobs": [
            {
                "id": j.id,
                "job_type": j.job_type,
                "status": j.status,
                "progress_pct": j.progress_pct,
                "error_message": j.error_message,
                "created_at": j.created_at.isoformat(),
            }
            for j in jobs
        ],
    }


@router.get("/workspaces/{workspace_id}/members")
def list_workspace_members(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(workspace_id, current_user, db, required_role="viewer")
    members = db.query(WorkspaceMember).filter(WorkspaceMember.workspace_id == workspace_id).all()
    result = []
    for m in members:
        u = db.get(User, m.user_id)
        if u:
            result.append(
                {
                    "member_id": m.id,
                    "user_id": u.id,
                    "email": u.email,
                    "full_name": u.full_name,
                    "role": m.role,
                    "joined_at": m.joined_at.isoformat(),
                }
            )
    return result


@router.post("/workspaces/{workspace_id}/members")
def invite_workspace_member(
    workspace_id: str,
    payload: MemberInvite,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(workspace_id, current_user, db, required_role="admin")
    target = db.query(User).filter(User.email == payload.email.lower()).first()
    if not target:
        raise HTTPException(
            status_code=404,
            detail="No registered NIRA user found with that email address.",
        )
    existing = (
        db.query(WorkspaceMember)
        .filter(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == target.id)
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="User is already a member of this workspace.")

    member = WorkspaceMember(workspace_id=workspace_id, user_id=target.id, role=payload.role)
    db.add(member)
    record_activity(
        db,
        workspace_id=workspace_id,
        user=current_user,
        action=f"Added {target.full_name} ({payload.role}) to workspace",
        target_type="member",
        target_id=target.id,
    )
    db.commit()
    return {"member_id": member.id, "user_id": target.id, "email": target.email, "role": member.role}


@router.patch("/workspaces/{workspace_id}/members/{member_id}")
def update_member_role(
    workspace_id: str,
    member_id: str,
    payload: MemberRoleUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(workspace_id, current_user, db, required_role="admin")
    member = db.get(WorkspaceMember, member_id)
    if not member or member.workspace_id != workspace_id:
        raise HTTPException(status_code=404, detail="Member not found.")
    if member.role == "owner":
        raise HTTPException(status_code=400, detail="Cannot downgrade workspace owner.")
    member.role = payload.role
    db.commit()
    return {"member_id": member.id, "role": member.role}


@router.delete("/workspaces/{workspace_id}/members/{member_id}")
def remove_workspace_member(
    workspace_id: str,
    member_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(workspace_id, current_user, db, required_role="admin")
    member = db.get(WorkspaceMember, member_id)
    if not member or member.workspace_id != workspace_id:
        raise HTTPException(status_code=404, detail="Member not found.")
    if member.role == "owner":
        raise HTTPException(status_code=400, detail="Cannot remove workspace owner.")
    db.delete(member)
    db.commit()
    return {"status": "removed"}


@router.get("/projects")
def list_projects(
    workspace_id: str = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(workspace_id, current_user, db, required_role="viewer")
    projects = (
        db.query(Project)
        .filter(Project.workspace_id == workspace_id)
        .order_by(Project.updated_at.desc())
        .all()
    )
    return [
        {
            "id": p.id,
            "workspace_id": p.workspace_id,
            "name": p.name,
            "description": p.description,
            "status": p.status,
            "created_at": p.created_at.isoformat(),
            "updated_at": p.updated_at.isoformat(),
        }
        for p in projects
    ]


@router.post("/projects", status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(payload.workspace_id, current_user, db, required_role="editor")
    project = Project(
        workspace_id=payload.workspace_id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        created_by=current_user.id,
    )
    db.add(project)
    db.flush()
    record_activity(
        db,
        workspace_id=payload.workspace_id,
        user=current_user,
        action=f"Created project '{project.name}'",
        target_type="project",
        target_id=project.id,
        project_id=project.id,
    )
    db.commit()
    db.refresh(project)
    return {
        "id": project.id,
        "workspace_id": project.workspace_id,
        "name": project.name,
        "description": project.description,
        "status": project.status,
        "created_at": project.created_at.isoformat(),
        "updated_at": project.updated_at.isoformat(),
    }


@router.delete("/projects/{project_id}")
def delete_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = require_project_access(project_id, current_user, db, required_role="admin")
    storage = get_storage()
    for doc in project.documents:
        if doc.storage_key:
            storage.delete(doc.storage_key)
        for v in doc.versions:
            if v.storage_key:
                storage.delete(v.storage_key)
    record_activity(
        db,
        workspace_id=project.workspace_id,
        user=current_user,
        action=f"Deleted project '{project.name}'",
        target_type="project",
        target_id=project.id,
    )
    db.delete(project)
    db.commit()
    return {"status": "deleted"}


@router.get("/projects/{project_id}/folders")
def list_folders(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_project_access(project_id, current_user, db, required_role="viewer")
    folders = db.query(Folder).filter(Folder.project_id == project_id).order_by(Folder.name.asc()).all()
    return [
        {
            "id": f.id,
            "project_id": f.project_id,
            "parent_id": f.parent_id,
            "name": f.name,
            "created_at": f.created_at.isoformat(),
        }
        for f in folders
    ]


@router.post("/projects/{project_id}/folders", status_code=status.HTTP_201_CREATED)
def create_folder(
    project_id: str,
    payload: FolderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = require_project_access(project_id, current_user, db, required_role="editor")
    folder = Folder(project_id=project_id, parent_id=payload.parent_id, name=payload.name.strip())
    db.add(folder)
    record_activity(
        db,
        workspace_id=project.workspace_id,
        user=current_user,
        action=f"Created folder '{folder.name}'",
        target_type="folder",
        target_id=folder.id,
        project_id=project_id,
    )
    db.commit()
    db.refresh(folder)
    return {"id": folder.id, "project_id": folder.project_id, "parent_id": folder.parent_id, "name": folder.name}


@router.get("/documents")
def list_documents(
    project_id: str = Query(...),
    doc_type: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_project_access(project_id, current_user, db, required_role="viewer")
    q = db.query(Document).filter(Document.project_id == project_id, Document.is_deleted.is_(False))
    if doc_type:
        q = q.filter(Document.doc_type == doc_type)
    docs = q.order_by(Document.updated_at.desc()).all()
    return [_serialize_doc(d) for d in docs]


@router.post("/documents", status_code=status.HTTP_201_CREATED)
def create_document(
    payload: DocumentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = require_project_access(payload.project_id, current_user, db, required_role="editor")
    ext_map = {
        "pdf": ".pdf",
        "word": ".docx",
        "excel": ".xlsx",
        "pptx": ".pptx",
        "latex": ".tex",
        "zip": ".zip",
        "diagram": ".mmd",
        "note": ".md",
        "dataset": ".csv",
    }
    ext = ext_map.get(payload.doc_type, ".txt")
    safe_title = re.sub(r"[^A-Za-z0-9._ -]+", "_", payload.title).strip() or "document"
    filename = payload.filename or f"{safe_title}{ext}"

    doc = Document(
        project_id=project.id,
        folder_id=payload.folder_id,
        title=payload.title.strip(),
        doc_type=payload.doc_type,
        filename=filename,
        content_json=json.dumps(payload.content_json if payload.content_json is not None else {}),
        content_text=payload.content_text,
        size_bytes=len(payload.content_text.encode("utf-8")),
        created_by=current_user.id,
        updated_by=current_user.id,
    )
    db.add(doc)
    db.flush()
    db.add(
        DocumentVersion(
            document_id=doc.id,
            version_number=1,
            summary="Initial creation",
            content_json=doc.content_json,
            content_text=doc.content_text,
            created_by=current_user.id,
        )
    )
    record_activity(
        db,
        workspace_id=project.workspace_id,
        user=current_user,
        action=f"Created {doc.doc_type} document '{doc.title}'",
        target_type="document",
        target_id=doc.id,
        project_id=project.id,
    )
    db.commit()
    db.refresh(doc)
    return _serialize_doc(doc)


@router.post("/documents/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(
    project_id: str = Query(...),
    folder_id: str | None = Query(default=None),
    doc_type: str | None = Query(default=None),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project, _ = require_project_access(project_id, current_user, db, required_role="editor")
    raw = await file.read()
    safe_name, sha256_hex = validate_upload_bytes(file.filename or "upload.bin", raw)

    ext = safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""
    inferred_type = doc_type or {
        "pdf": "pdf",
        "docx": "word",
        "xlsx": "excel",
        "pptx": "pptx",
        "tex": "latex",
        "bib": "latex",
        "zip": "zip",
        "csv": "dataset",
        "tsv": "dataset",
        "md": "note",
        "txt": "note",
        "mmd": "diagram",
    }.get(ext, "note")

    storage = get_storage()
    key = build_storage_key(project.workspace_id, project.id, safe_name)
    storage.save_bytes(key, raw, content_type=file.content_type or "application/octet-stream")

    content_text = ""
    if inferred_type in {"latex", "note", "diagram", "dataset"}:
        content_text = raw.decode("utf-8", errors="replace")[:500000]

    doc = Document(
        project_id=project.id,
        folder_id=folder_id,
        title=safe_name,
        doc_type=inferred_type,
        filename=safe_name,
        mime_type=file.content_type or "application/octet-stream",
        storage_key=key,
        size_bytes=len(raw),
        sha256=sha256_hex,
        content_text=content_text,
        created_by=current_user.id,
        updated_by=current_user.id,
    )
    db.add(doc)
    db.flush()
    db.add(
        DocumentVersion(
            document_id=doc.id,
            version_number=1,
            summary="Uploaded file",
            storage_key=key,
            content_text=content_text,
            created_by=current_user.id,
        )
    )
    record_activity(
        db,
        workspace_id=project.workspace_id,
        user=current_user,
        action=f"Uploaded '{safe_name}'",
        target_type="document",
        target_id=doc.id,
        project_id=project.id,
    )
    db.commit()
    db.refresh(doc)
    return _serialize_doc(doc)


@router.get("/documents/{document_id}")
def get_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.get(Document, document_id)
    if not doc or doc.is_deleted:
        raise HTTPException(status_code=404, detail="Document not found.")
    require_project_access(doc.project_id, current_user, db, required_role="viewer")
    return _serialize_doc(doc)


@router.get("/documents/{document_id}/download")
def download_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.get(Document, document_id)
    if not doc or doc.is_deleted:
        raise HTTPException(status_code=404, detail="Document not found.")
    require_project_access(doc.project_id, current_user, db, required_role="viewer")

    if doc.storage_key:
        data = get_storage().read_bytes(doc.storage_key)
    else:
        data = (doc.content_text or doc.content_json).encode("utf-8")

    return Response(
        content=data,
        media_type=doc.mime_type or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{doc.filename}"'},
    )


@router.patch("/documents/{document_id}")
def update_document(
    document_id: str,
    payload: DocumentUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.get(Document, document_id)
    if not doc or doc.is_deleted:
        raise HTTPException(status_code=404, detail="Document not found.")
    project, _ = require_project_access(doc.project_id, current_user, db, required_role="editor")

    if payload.title is not None:
        doc.title = payload.title.strip()
    if payload.folder_id is not None:
        doc.folder_id = payload.folder_id
    if payload.content_json is not None:
        doc.content_json = json.dumps(payload.content_json)
    if payload.content_text is not None:
        doc.content_text = payload.content_text
        doc.size_bytes = len(payload.content_text.encode("utf-8"))

    doc.updated_by = current_user.id
    if payload.create_version:
        doc.version += 1
        db.add(
            DocumentVersion(
                document_id=doc.id,
                version_number=doc.version,
                summary=payload.version_summary,
                storage_key=doc.storage_key,
                content_json=doc.content_json,
                content_text=doc.content_text,
                created_by=current_user.id,
            )
        )
    db.commit()
    db.refresh(doc)
    return _serialize_doc(doc)


@router.delete("/documents/{document_id}")
def delete_document(
    document_id: str,
    permanent: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    project, _ = require_project_access(doc.project_id, current_user, db, required_role="editor")

    if permanent:
        storage = get_storage()
        if doc.storage_key:
            storage.delete(doc.storage_key)
        for v in doc.versions:
            if v.storage_key:
                storage.delete(v.storage_key)
        db.delete(doc)
    else:
        doc.is_deleted = True

    record_activity(
        db,
        workspace_id=project.workspace_id,
        user=current_user,
        action=f"{'Permanently deleted' if permanent else 'Moved to trash'} '{doc.title}'",
        target_type="document",
        target_id=doc.id,
        project_id=project.id,
    )
    db.commit()
    return {"status": "deleted", "permanent": permanent}


@router.get("/documents/{document_id}/versions")
def list_document_versions(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    require_project_access(doc.project_id, current_user, db, required_role="viewer")
    versions = (
        db.query(DocumentVersion)
        .filter(DocumentVersion.document_id == document_id)
        .order_by(DocumentVersion.version_number.desc())
        .all()
    )
    return [
        {
            "id": v.id,
            "version_number": v.version_number,
            "summary": v.summary,
            "created_at": v.created_at.isoformat(),
        }
        for v in versions
    ]


@router.post("/documents/{document_id}/versions/{version_id}/restore")
def restore_document_version(
    document_id: str,
    version_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    project, _ = require_project_access(doc.project_id, current_user, db, required_role="editor")
    ver = db.get(DocumentVersion, version_id)
    if not ver or ver.document_id != document_id:
        raise HTTPException(status_code=404, detail="Version not found.")

    doc.content_json = ver.content_json
    doc.content_text = ver.content_text
    doc.storage_key = ver.storage_key
    doc.version += 1
    doc.is_deleted = False
    db.add(
        DocumentVersion(
            document_id=doc.id,
            version_number=doc.version,
            summary=f"Restored from v{ver.version_number}",
            storage_key=doc.storage_key,
            content_json=doc.content_json,
            content_text=doc.content_text,
            created_by=current_user.id,
        )
    )
    record_activity(
        db,
        workspace_id=project.workspace_id,
        user=current_user,
        action=f"Restored '{doc.title}' to v{ver.version_number}",
        target_type="document",
        target_id=doc.id,
        project_id=project.id,
    )
    db.commit()
    db.refresh(doc)
    return _serialize_doc(doc)


@router.get("/documents/{document_id}/comments")
def list_comments(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    require_project_access(doc.project_id, current_user, db, required_role="viewer")
    comments = (
        db.query(Comment)
        .filter(Comment.document_id == document_id)
        .order_by(Comment.created_at.asc())
        .all()
    )
    return [
        {
            "id": c.id,
            "author_name": c.author_name,
            "body": c.body,
            "anchor": json.loads(c.anchor_json or "{}"),
            "resolved": c.resolved,
            "created_at": c.created_at.isoformat(),
        }
        for c in comments
    ]


@router.post("/documents/{document_id}/comments", status_code=status.HTTP_201_CREATED)
def add_comment(
    document_id: str,
    payload: CommentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    project, _ = require_project_access(doc.project_id, current_user, db, required_role="viewer")
    comment = Comment(
        document_id=document_id,
        author_id=current_user.id,
        author_name=current_user.full_name,
        body=payload.body.strip(),
        anchor_json=json.dumps(payload.anchor or {}),
    )
    db.add(comment)
    record_activity(
        db,
        workspace_id=project.workspace_id,
        user=current_user,
        action=f"Commented on '{doc.title}'",
        target_type="comment",
        target_id=doc.id,
        project_id=project.id,
    )
    db.commit()
    db.refresh(comment)
    return {
        "id": comment.id,
        "author_name": comment.author_name,
        "body": comment.body,
        "anchor": json.loads(comment.anchor_json or "{}"),
        "resolved": comment.resolved,
        "created_at": comment.created_at.isoformat(),
    }


@router.get("/workspaces/{workspace_id}/backup")
def download_local_backup(
    workspace_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(workspace_id, current_user, db, required_role="owner")
    storage = get_storage()
    if not isinstance(storage, LocalStorageBackend):
        raise HTTPException(
            status_code=400,
            detail="ZIP snapshot backup is supported for LocalStorageBackend; use object-store replication for S3.",
        )
    archive = storage.create_backup_archive()
    record_audit(db, event_type="storage.backup_exported", user_id=current_user.id, workspace_id=workspace_id, request=request)
    db.commit()
    return Response(
        content=archive,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="nira_local_backup.zip"'},
    )
