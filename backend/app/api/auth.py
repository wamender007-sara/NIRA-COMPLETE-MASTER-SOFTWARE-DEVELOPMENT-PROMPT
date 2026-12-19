"""Authentication, user profile, retention settings, and permanent deletion routes."""

from __future__ import annotations

import json
import re
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, record_activity, record_audit
from app.core.security import (
    create_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.core.storage import get_storage
from app.db.models import AuditLog, Document, Project, User, Workspace, WorkspaceMember
from app.db.session import get_db

router = APIRouter(prefix="/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=8, max_length=128)
    workspace_name: str | None = Field(default=None, max_length=160)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str


class UpdateSettingsRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    theme_preference: str | None = Field(default=None, pattern="^(light|dark|system)$")
    retention_days: int | None = Field(default=None, ge=1, le=3650)


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return f"{slug or 'research'}-{uuid4().hex[:6]}"


def _serialize_user(user: User, db: Session) -> dict:
    memberships = (
        db.query(WorkspaceMember)
        .filter(WorkspaceMember.user_id == user.id)
        .all()
    )
    workspaces = []
    for m in memberships:
        ws = db.get(Workspace, m.workspace_id)
        if ws:
            workspaces.append(
                {
                    "id": ws.id,
                    "name": ws.name,
                    "slug": ws.slug,
                    "role": m.role,
                    "retention_days": ws.retention_days,
                }
            )
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "theme_preference": user.theme_preference,
        "ai_usage_tokens": user.ai_usage_tokens,
        "ai_requests_count": user.ai_requests_count,
        "retention_days": user.retention_days,
        "workspaces": workspaces,
        "created_at": user.created_at.isoformat(),
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.flush()

    ws_name = (payload.workspace_name or f"{user.full_name}'s Research Lab").strip()
    workspace = Workspace(
        name=ws_name,
        slug=_slugify(ws_name),
        owner_id=user.id,
    )
    db.add(workspace)
    db.flush()

    member = WorkspaceMember(
        workspace_id=workspace.id,
        user_id=user.id,
        role="owner",
    )
    db.add(member)

    starter_project = Project(
        workspace_id=workspace.id,
        name="Getting Started Research",
        description="Default research project for papers, experiments, citations, and deliverables.",
        created_by=user.id,
    )
    db.add(starter_project)
    db.flush()

    record_activity(
        db,
        workspace_id=workspace.id,
        user=user,
        action="Initialized research workspace",
        target_type="workspace",
        target_id=workspace.id,
        project_id=starter_project.id,
    )
    record_audit(
        db,
        event_type="auth.register",
        user_id=user.id,
        workspace_id=workspace.id,
        request=request,
        details={"email": user.email},
    )
    db.commit()
    db.refresh(user)

    access_token = create_token(user.id, token_type="access")
    refresh_token = create_token(user.id, token_type="refresh")
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": _serialize_user(user, db),
    }


@router.post("/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        record_audit(
            db,
            event_type="auth.login_failed",
            request=request,
            details={"email": payload.email.lower()},
        )
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled.")

    record_audit(db, event_type="auth.login_success", user_id=user.id, request=request)
    db.commit()

    return {
        "access_token": create_token(user.id, token_type="access"),
        "refresh_token": create_token(user.id, token_type="refresh"),
        "token_type": "bearer",
        "user": _serialize_user(user, db),
    }


@router.post("/refresh")
def refresh_tokens(payload: RefreshRequest, db: Session = Depends(get_db)):
    claims = decode_token(payload.refresh_token, expected_type="refresh")
    user = db.get(User, claims.get("sub"))
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Invalid refresh token subject.")
    return {
        "access_token": create_token(user.id, token_type="access"),
        "refresh_token": create_token(user.id, token_type="refresh"),
        "token_type": "bearer",
    }


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _serialize_user(current_user, db)


@router.patch("/me")
def update_me(
    payload: UpdateSettingsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.theme_preference is not None:
        current_user.theme_preference = payload.theme_preference
    if payload.retention_days is not None:
        current_user.retention_days = payload.retention_days
    db.commit()
    db.refresh(current_user)
    return _serialize_user(current_user, db)


@router.get("/audit-logs")
def get_my_audit_logs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.user_id == current_user.id)
        .order_by(AuditLog.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": log.id,
            "event_type": log.event_type,
            "ip_address": log.ip_address,
            "details": json.loads(log.details_json or "{}"),
            "created_at": log.created_at.isoformat(),
        }
        for log in logs
    ]


@router.delete("/me")
def permanently_delete_account(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Permanent deletion workflow: purges owned workspace storage objects, DB records, and user."""
    storage = get_storage()
    owned_workspaces = db.query(Workspace).filter(Workspace.owner_id == current_user.id).all()
    for ws in owned_workspaces:
        projects = db.query(Project).filter(Project.workspace_id == ws.id).all()
        for proj in projects:
            docs = db.query(Document).filter(Document.project_id == proj.id).all()
            for doc in docs:
                if doc.storage_key:
                    storage.delete(doc.storage_key)
                for ver in doc.versions:
                    if ver.storage_key:
                        storage.delete(ver.storage_key)
        db.delete(ws)

    record_audit(
        db,
        event_type="auth.account_deleted",
        user_id=current_user.id,
        request=request,
        details={"email": current_user.email},
    )
    db.delete(current_user)
    db.commit()
    return {"status": "deleted", "message": "Account and owned workspace data permanently purged."}
