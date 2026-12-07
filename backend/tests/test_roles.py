"""Roles: admin vs editor permissions + user management."""
import uuid

import pytest

S = uuid.uuid4().hex[:8]


@pytest.fixture()
def editor_headers(client, admin_headers):
    uname = f"ed-{S}-{uuid.uuid4().hex[:6]}"
    r = client.post("/api/v1/admin/users", headers=admin_headers,
                    json={"username": uname, "password": "EditorPass123!",
                          "role": "editor"})
    assert r.status_code == 201, r.text
    r = client.post("/api/v1/auth/login",
                    json={"username": uname, "password": "EditorPass123!"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _mk_audio(client, headers, title, status="draft"):
    r = client.post("/api/v1/admin/audio", headers=headers,
                    json={"title": title, "status": status})
    assert r.status_code == 201, r.text
    return r.json()


def test_admin_can_create_editor_user(client, admin_headers):
    uname = f"newed-{S}"
    r = client.post("/api/v1/admin/users", headers=admin_headers,
                    json={"username": uname, "password": "EditorPass123!",
                          "role": "editor"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["username"] == uname and body["role"] == "editor"
    assert "password_hash" not in body and "password" not in body
    # The new editor can log in.
    r = client.post("/api/v1/auth/login",
                    json={"username": uname, "password": "EditorPass123!"})
    assert r.status_code == 200


def test_create_user_validation(client, admin_headers):
    # Invalid roles are rejected (only admin/editor assignable).
    for bad_role in ("user", "superuser", "ADMIN"):
        r = client.post("/api/v1/admin/users", headers=admin_headers,
                        json={"username": f"bad-{S}-{bad_role}",
                              "password": "Password123!", "role": bad_role})
        assert r.status_code == 400, (bad_role, r.text)
    # Duplicate username -> 409.
    uname = f"dup-{S}"
    assert client.post("/api/v1/admin/users", headers=admin_headers,
                       json={"username": uname, "password": "Password123!",
                             "role": "editor"}).status_code == 201
    r = client.post("/api/v1/admin/users", headers=admin_headers,
                    json={"username": uname, "password": "Password123!",
                          "role": "editor"})
    assert r.status_code == 409
    # Short password -> 422.
    r = client.post("/api/v1/admin/users", headers=admin_headers,
                    json={"username": f"short-{S}", "password": "abc",
                          "role": "editor"})
    assert r.status_code == 422


def test_editor_forbidden_from_user_management(client, editor_headers):
    assert client.get("/api/v1/admin/users", headers=editor_headers).status_code == 403
    r = client.post("/api/v1/admin/users", headers=editor_headers,
                    json={"username": f"x-{S}", "password": "Password123!",
                          "role": "editor"})
    assert r.status_code == 403
    assert client.put("/api/v1/admin/users/1", headers=editor_headers,
                      json={"role": "editor"}).status_code == 403
    assert client.delete("/api/v1/admin/users/1",
                         headers=editor_headers).status_code == 403


def test_user_management_requires_auth(client):
    assert client.get("/api/v1/admin/users").status_code == 401


def test_editor_can_do_content_crud(client, editor_headers):
    item = _mk_audio(client, editor_headers, f"EdAudio-{S}")
    assert item["status"] == "draft"
    rows = client.get("/api/v1/admin/audio", headers=editor_headers,
                      params={"q": S}).json()["items"]
    assert any(it["id"] == item["id"] for it in rows)
    r = client.put(f"/api/v1/admin/audio/{item['id']}", headers=editor_headers,
                   json={"title": f"EdAudio2-{S}"})
    assert r.status_code == 200
    # Editor MAY delete a draft.
    assert client.delete(f"/api/v1/admin/audio/{item['id']}",
                         headers=editor_headers).status_code == 204


def test_editor_cannot_delete_published_content(client, admin_headers,
                                                editor_headers):
    item = _mk_audio(client, admin_headers, f"PubAudio-{S}", status="published")
    # Editor delete of published content -> 403, item survives.
    r = client.delete(f"/api/v1/admin/audio/{item['id']}",
                      headers=editor_headers)
    assert r.status_code == 403, r.text
    assert client.get(f"/api/v1/admin/audio/{item['id']}",
                      headers=admin_headers).status_code == 200
    # Admin delete works.
    assert client.delete(f"/api/v1/admin/audio/{item['id']}",
                         headers=admin_headers).status_code == 204


def test_update_user_role_and_password(client, admin_headers):
    uname = f"upd-{S}"
    r = client.post("/api/v1/admin/users", headers=admin_headers,
                    json={"username": uname, "password": "Password123!",
                          "role": "editor"})
    uid = r.json()["id"]
    # Promote to admin.
    r = client.put(f"/api/v1/admin/users/{uid}", headers=admin_headers,
                   json={"role": "admin"})
    assert r.status_code == 200 and r.json()["role"] == "admin"
    # Rotate password; new password logs in.
    r = client.put(f"/api/v1/admin/users/{uid}", headers=admin_headers,
                   json={"password": "NewPass456!"})
    assert r.status_code == 200
    r = client.post("/api/v1/auth/login",
                    json={"username": uname, "password": "NewPass456!"})
    assert r.status_code == 200
    # Invalid role on update -> 400.
    r = client.put(f"/api/v1/admin/users/{uid}", headers=admin_headers,
                   json={"role": "nobody"})
    assert r.status_code == 400
    # Clean up (demote first so the delete is not removing an admin).
    client.put(f"/api/v1/admin/users/{uid}", headers=admin_headers,
               json={"role": "editor"})
    assert client.delete(f"/api/v1/admin/users/{uid}",
                         headers=admin_headers).status_code == 204


def test_cannot_delete_self(client, admin_headers):
    me = client.get("/api/v1/auth/me", headers=admin_headers).json()
    r = client.delete(f"/api/v1/admin/users/{me['id']}", headers=admin_headers)
    assert r.status_code == 400, r.text


def test_admin_can_delete_other_admin_when_two_exist(client, admin_headers):
    uname = f"second-{S}"
    r = client.post("/api/v1/admin/users", headers=admin_headers,
                    json={"username": uname, "password": "Password123!",
                          "role": "admin"})
    uid = r.json()["id"]
    # Two admins exist, so deleting one is allowed.
    assert client.delete(f"/api/v1/admin/users/{uid}",
                         headers=admin_headers).status_code == 204
    assert client.get("/api/v1/admin/users", headers=admin_headers).status_code == 200
