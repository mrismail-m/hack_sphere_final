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
