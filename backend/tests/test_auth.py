"""Auth tests: login success/failure, token validity, password flows, RBAC."""
from datetime import datetime, timedelta, timezone

from jose import jwt

from app.config import settings


def test_login_success(client):
    r = client.post("/api/v1/auth/login",
                    json={"username": "admin", "password": "AdminPass123!"})
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]


def test_login_wrong_password(client):
    r = client.post("/api/v1/auth/login",
                    json={"username": "admin", "password": "wrong-password"})
    assert r.status_code == 401
    assert "detail" in r.json()


def test_login_unknown_user(client):
    r = client.post("/api/v1/auth/login",
                    json={"username": "nobody", "password": "whatever123"})
    assert r.status_code == 401


def test_me_with_token(client, admin_headers):
    r = client.get("/api/v1/auth/me", headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["username"] == "admin"
    assert r.json()["role"] == "admin"


def test_me_without_token(client):
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 401


def test_invalid_token_rejected(client):
    r = client.get("/api/v1/auth/me",
                   headers={"Authorization": "Bearer not.a.real.token"})
    assert r.status_code == 401


def test_expired_token_rejected(client):
    past = datetime.now(timezone.utc) - timedelta(minutes=5)
    token = jwt.encode(
        {"sub": "admin", "iat": past, "exp": past},
        settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM,
    )
    r = client.get("/api/v1/auth/me",
                   headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_change_password(client, admin_headers):
    r = client.post("/api/v1/auth/change-password", headers=admin_headers,
                    json={"current_password": "AdminPass123!",
                          "new_password": "NewAdminPass456!"})
    assert r.status_code == 200
    # New password works, old one does not.
    assert client.post("/api/v1/auth/login",
                       json={"username": "admin",
                             "password": "NewAdminPass456!"}).status_code == 200
    assert client.post("/api/v1/auth/login",
                       json={"username": "admin",
                             "password": "AdminPass123!"}).status_code == 401
    # Restore the fixture password for the rest of the suite.
    r2 = client.post("/api/v1/auth/change-password",
                     headers={"Authorization": "Bearer " + client.post(
                         "/api/v1/auth/login",
                         json={"username": "admin",
                               "password": "NewAdminPass456!"}).json()["access_token"]},
                     json={"current_password": "NewAdminPass456!",
                           "new_password": "AdminPass123!"})
    assert r2.status_code == 200


def test_change_password_wrong_current(client, admin_headers):
    r = client.post("/api/v1/auth/change-password", headers=admin_headers,
                    json={"current_password": "nope",
                          "new_password": "NewAdminPass456!"})
    assert r.status_code == 401


def test_admin_only_endpoint_401_without_token(client):
    r = client.get("/api/v1/admin/stats")
    assert r.status_code == 401


def test_admin_only_endpoint_403_for_non_admin(client, reader_headers):
    r = client.get("/api/v1/admin/stats", headers=reader_headers)
    assert r.status_code == 403


def test_admin_reset_password(client, admin_headers):
    r = client.post("/api/v1/auth/admin/reset-password", headers=admin_headers,
                    json={"username": "reader", "new_password": "ReaderNew789!"})
    assert r.status_code == 200
    assert client.post("/api/v1/auth/login",
                       json={"username": "reader",
                             "password": "ReaderNew789!"}).status_code == 200
    # Restore reader password.
    client.post("/api/v1/auth/admin/reset-password", headers=admin_headers,
                json={"username": "reader", "new_password": "ReaderPass123!"})


def test_admin_reset_password_unknown_user(client, admin_headers):
    r = client.post("/api/v1/auth/admin/reset-password", headers=admin_headers,
                    json={"username": "ghost", "new_password": "SomePass123!"})
    assert r.status_code == 404


def test_admin_reset_password_requires_admin(client, reader_headers):
    r = client.post("/api/v1/auth/admin/reset-password", headers=reader_headers,
                    json={"username": "admin", "new_password": "SomePass123!"})
    assert r.status_code == 403
