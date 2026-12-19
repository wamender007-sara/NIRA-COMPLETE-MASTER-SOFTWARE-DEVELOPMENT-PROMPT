"""Stage 1 automated tests: auth, RBAC, DB persistence, document versions, file upload security."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password, verify_password
from app.core.storage import LocalStorageBackend


def test_argon2_password_hashing():
    hashed = hash_password("Researcher!2026")
    assert hashed.startswith("$argon2id$")
    assert verify_password("Researcher!2026", hashed) is True
    assert verify_password("WrongPass", hashed) is False


def test_local_storage_path_traversal_blocked(tmp_path: Path):
    storage = LocalStorageBackend(tmp_path)
    storage.save_bytes("ok/sample.txt", b"hello")
    assert storage.read_bytes("ok/sample.txt") == b"hello"
    with pytest.raises(ValueError):
        storage.save_bytes("../../escape.txt", b"bad")


def test_auth_workspace_rbac_and_document_lifecycle(test_client: TestClient):
    r1 = test_client.post(
        "/api/v1/auth/register",
        json={
            "email": "alice@nira.edu",
            "full_name": "Dr. Alice Chen",
            "password": "StrongPassword123!",
            "workspace_name": "Quantum ML Lab",
        },
    )
    assert r1.status_code == 201, r1.text
    data1 = r1.json()
    token1 = data1["access_token"]
    ws_id = data1["user"]["workspaces"][0]["id"]
    headers1 = {"Authorization": f"Bearer {token1}"}

    r2 = test_client.post(
        "/api/v1/auth/register",
        json={
            "email": "bob@nira.edu",
            "full_name": "Bob Reviewer",
            "password": "StrongPassword123!",
        },
    )
    assert r2.status_code == 201
    headers2 = {"Authorization": f"Bearer {r2.json()['access_token']}"}

    # Bob cannot access Alice's workspace before invite
    forbidden = test_client.get(f"/api/v1/workspaces/{ws_id}/overview", headers=headers2)
    assert forbidden.status_code == 403

    # Alice invites Bob as viewer
    inv = test_client.post(
        f"/api/v1/workspaces/{ws_id}/members",
        json={"email": "bob@nira.edu", "role": "viewer"},
        headers=headers1,
    )
    assert inv.status_code == 200

    # Bob can view overview, cannot create project
    ok_view = test_client.get(f"/api/v1/workspaces/{ws_id}/overview", headers=headers2)
    assert ok_view.status_code == 200
    no_create = test_client.post(
        "/api/v1/projects",
        json={"workspace_id": ws_id, "name": "Unauthorized"},
        headers=headers2,
    )
    assert no_create.status_code == 403

    # Alice creates project, document, updates version, restores version
    proj = test_client.post(
        "/api/v1/projects",
        json={"workspace_id": ws_id, "name": "Neural Scaling Paper", "description": "Experiments"},
        headers=headers1,
    )
    assert proj.status_code == 201
    proj_id = proj.json()["id"]

    doc = test_client.post(
        "/api/v1/documents",
        json={
            "project_id": proj_id,
            "title": "Draft Abstract",
            "doc_type": "note",
            "content_text": "Initial draft v1",
        },
        headers=headers1,
    )
    assert doc.status_code == 201
    doc_id = doc.json()["id"]

    upd = test_client.patch(
        f"/api/v1/documents/{doc_id}",
        json={"content_text": "Revised draft v2", "version_summary": "Edited abstract"},
        headers=headers1,
    )
    assert upd.status_code == 200
    assert upd.json()["version"] == 2

    versions = test_client.get(f"/api/v1/documents/{doc_id}/versions", headers=headers1).json()
    assert len(versions) == 2
    v1_id = [v["id"] for v in versions if v["version_number"] == 1][0]

    restored = test_client.post(f"/api/v1/documents/{doc_id}/versions/{v1_id}/restore", headers=headers1)
    assert restored.status_code == 200
    assert restored.json()["content_text"] == "Initial draft v1"
    assert restored.json()["version"] == 3

    # Upload validation blocks spoofed PDF magic bytes
    bad_upload = test_client.post(
        f"/api/v1/documents/upload?project_id={proj_id}",
        files={"file": ("fake.pdf", b"not actually a pdf", "application/pdf")},
        headers=headers1,
    )
    assert bad_upload.status_code == 400

    # Valid markdown upload succeeds
    good_upload = test_client.post(
        f"/api/v1/documents/upload?project_id={proj_id}",
        files={"file": ("notes.md", b"# Methodology\nSample notes.", "text/markdown")},
        headers=headers1,
    )
    assert good_upload.status_code == 201
    assert good_upload.json()["sha256"]
