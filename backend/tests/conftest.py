"""Pytest fixtures: fresh test DB (migrations applied), TestClient, tokens."""
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from app import auth  # noqa: E402
from app.config import settings  # noqa: E402
from app.database import apply_migrations, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402

TEST_DB_URL = settings.TEST_DATABASE_URL
assert TEST_DB_URL, "TEST_DATABASE_URL must be set in backend/.env"

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "AdminPass123!"
READER_USERNAME = "reader"
READER_PASSWORD = "ReaderPass123!"


@pytest.fixture(scope="session", autouse=True)
def _fresh_test_db():
    eng = create_engine(TEST_DB_URL)
    with eng.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    eng.dispose()
    apply_migrations(TEST_DB_URL)
    test_engine = create_engine(TEST_DB_URL)
    TestSession = sessionmaker(bind=test_engine)
    db = TestSession()
    db.add(User(username=ADMIN_USERNAME,
                password_hash=auth.hash_password(ADMIN_PASSWORD), role="admin"))
    db.add(User(username=READER_USERNAME,
                password_hash=auth.hash_password(READER_PASSWORD), role="user"))
    db.commit()
    db.close()
    test_engine.dispose()
    yield


@pytest.fixture()
def db_session():
    eng = create_engine(TEST_DB_URL)
    TestSession = sessionmaker(bind=eng)
    session = TestSession()
    yield session
    session.close()
    eng.dispose()


@pytest.fixture()
def client(db_session):
    def _override():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def admin_token(client):
    r = client.post("/api/v1/auth/login",
                    json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


@pytest.fixture()
def reader_token(client):
    r = client.post("/api/v1/auth/login",
                    json={"username": READER_USERNAME, "password": READER_PASSWORD})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


@pytest.fixture()
def admin_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture()
def reader_headers(reader_token):
    return {"Authorization": f"Bearer {reader_token}"}
