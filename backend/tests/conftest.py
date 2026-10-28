import os
import sys

import pytest

# Let tests import main, database, routers from the backend folder.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import database as db  # noqa: E402


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    """Every test gets its own fresh database file, so tests never touch nsj_wager.db."""
    path = str(tmp_path / "test.db")
    monkeypatch.setattr(db, "DB_PATH", path)
    return path


@pytest.fixture
def client(db_path):
    from fastapi.testclient import TestClient
    from main import app

    with TestClient(app) as c:  # runs startup, which creates tables + test users
        yield c
