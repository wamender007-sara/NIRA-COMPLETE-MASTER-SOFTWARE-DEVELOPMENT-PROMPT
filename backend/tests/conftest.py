"""Shared pytest fixtures providing isolated temporary database and storage."""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.session import init_db
from app.main import create_app


@pytest.fixture(scope="session")
def test_client(tmp_path_factory):
    tmp_dir = tmp_path_factory.mktemp("nira_test_suite")
    os.environ["DATABASE_URL"] = f"sqlite:///{tmp_dir}/nira_test.db"
    os.environ["LOCAL_STORAGE_ROOT"] = str(tmp_dir / "files")
    os.environ["LOG_DIR"] = str(tmp_dir / "logs")
    os.environ["DEFAULT_AI_PROVIDER"] = "local"
    get_settings.cache_clear()
    init_db()
    app = create_app()
    with TestClient(app) as tc:
        yield tc
