"""Shared FastAPI dependencies: auth user, RBAC workspace/project checks, audit logging."""

from __future__ import annotations

import json
from typing import Any

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_token, has_role_permission
from app.db.models import ActivityLog, AuditLog, Project, User, Workspace, WorkspaceMember
from app.db.session import get_db

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization Bearer token.",
        )
    payload = decode_token(credentials.credentials, expected_type="access")
    user_id = payload.get("sub")
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
        )
    return user


def require_workspace_access(
    workspace_id: str,
    user: User,
    db: Session,
    required_role: str = "viewer",
) -> WorkspaceMember:
    membership = (
        db.query(WorkspaceMember)
        .filter(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user.id,
        )
        .first()
    )
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this workspace.",
        )
    if not has_role_permission(membership.role, required_role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Insufficient permissions: '{required_role}' role required.",
        )
    return membership


def require_project_access(
    project_id: str,
    user: User,
    db: Session,
    required_role: str = "viewer",
) -> tuple[Project, WorkspaceMember]:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    membership = require_workspace_access(project.workspace_id, user, db, required_role=required_role)
    return project, membership


def record_activity(
    db: Session,
    workspace_id: str,
    user: User | None,
    action: str,
    target_type: str = "document",
    target_id: str = "",
    project_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    log = ActivityLog(
        workspace_id=workspace_id,
        project_id=project_id,
        user_id=user.id if user else None,
        user_name=user.full_name if user else "System",
        action=action,
        target_type=target_type,
        target_id=target_id,
        details_json=json.dumps(details or {}),
    )
    db.add(log)


def record_audit(
    db: Session,
    event_type: str,
    user_id: str | None = None,
    workspace_id: str | None = None,
    request: Request | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    ip = request.client.host if request and request.client else ""
    audit = AuditLog(
        user_id=user_id,
        workspace_id=workspace_id,
        event_type=event_type,
        ip_address=ip,
        details_json=json.dumps(details or {}),
    )
    db.add(audit)
