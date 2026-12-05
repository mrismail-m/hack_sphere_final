"""Shared test setup: every test run uses a throwaway DB, never data/app.db."""
import os
import tempfile
from pathlib import Path

import pytest

# Set before any backend.app import so cached settings pick it up.
_TMP = Path(tempfile.mkdtemp(prefix="kiryana-test-"))
os.environ["DB_PATH"] = str(_TMP / "app.db")
os.environ["DATA_DIR"] = str(_TMP / "data")
os.environ["OUTPUTS_DIR"] = str(_TMP / "outputs")
os.environ["LOGS_DIR"] = str(_TMP / "logs")
os.environ.setdefault("PHONE_PEPPER", "test-pepper")


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture
def fresh_db():
    """Empty schema for one test (drops every table first)."""
    from sqlmodel import SQLModel

    import backend.app.models  # noqa: F401
    from backend.app.db import get_engine, init_db

    SQLModel.metadata.drop_all(get_engine())
    init_db()
    yield get_engine()


@pytest.fixture
def seeded_db(fresh_db):
    """Fresh DB loaded from seed/ files."""
    from backend.app.importer.loader import seed

    reports = seed()
    assert all(r.rows_err == 0 for r in reports), [r.to_dict() for r in reports]
    yield fresh_db
