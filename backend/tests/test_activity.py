"""Activity log, biography reorder, and extended stats."""
import io
import uuid

S = uuid.uuid4().hex[:8]


def _activity(client, headers, **params):
    params.setdefault("per_page", 100)
    r = client.get("/api/v1/admin/activity", headers=headers, params=params)
    assert r.status_code == 200, r.text
    return r.json()["items"]


def _find(entries, action, entity_type=None, entity_id=None):
    return [e for e in entries
            if e["action"] == action
            and (entity_type is None or e["entity_type"] == entity_type)
            and (entity_id is None or e["entity_id"] == entity_id)]


def test_activity_records_crud_and_publish(client, admin_headers):
    r = client.post("/api/v1/admin/audio", headers=admin_headers,
                    json={"title": f"Act-{S}", "status": "draft"})
    item_id = r.json()["id"]
    entries = _activity(client, admin_headers)
    assert _find(entries, "create", "audio_items", item_id)

    client.put(f"/api/v1/admin/audio/{item_id}", headers=admin_headers,
               json={"title": f"Act2-{S}"})
    entries = _activity(client, admin_headers)
    assert _find(entries, "update", "audio_items", item_id)

    client.put(f"/api/v1/admin/audio/{item_id}", headers=admin_headers,
               json={"status": "published"})
    entries = _activity(client, admin_headers)
    assert _find(entries, "publish", "audio_items", item_id)

    assert client.delete(f"/api/v1/admin/audio/{item_id}",
                         headers=admin_headers).status_code == 204
    entries = _activity(client, admin_headers)
    assert _find(entries, "delete", "audio_items", item_id)


def test_activity_records_testimonial_moderation(client, admin_headers):
    r = client.post("/api/v1/testimonials/submit",
                    json={"name": f"Person-{S}", "text": "A" * 20 + f" {S}"})
    assert r.status_code == 201, r.text
    tid = r.json()["id"]
    client.post(f"/api/v1/admin/testimonials/{tid}/approve",
                headers=admin_headers)
    entries = _activity(client, admin_headers)
    assert _find(entries, "approve", "testimonials", tid)

    r = client.post("/api/v1/testimonials/submit",
                    json={"name": f"Person2-{S}", "text": "B" * 20 + f" {S}"})
    tid2 = r.json()["id"]
    client.post(f"/api/v1/admin/testimonials/{tid2}/reject",
                headers=admin_headers)
    entries = _activity(client, admin_headers)
    assert _find(entries, "reject", "testimonials", tid2)


def test_activity_records_uploads_and_files(client, admin_headers):
    tag = f"actup-{S}"
    r = client.post("/api/v1/admin/uploads/bulk", headers=admin_headers,
                    files=[("files", (f"{tag}.mp3",
                                      io.BytesIO(b"ID3" + tag.encode() +
                                                 b"\x00" * 100),
                                      "audio/mpeg"))],
                    data={"section": "audio"})
    file_id = r.json()["results"][0]["file_id"]
    entries = _activity(client, admin_headers)
    bulk = [e for e in entries if e["action"] == "upload"
            and e["detail"] and "bulk upload" in e["detail"]]
    assert bulk, "one bulk-upload entry expected"
    assert "1 stored" in bulk[0]["detail"]

    r = client.post("/api/v1/uploads", headers=admin_headers,
                    files={"file": (f"single-{S}.mp3",
                                    io.BytesIO(b"ID3" + tag.encode() +
                                               b"\x00" * 50),
                                    "audio/mpeg")},
                    data={"type": "audio"})
    assert r.status_code == 201
    entries = _activity(client, admin_headers)
    assert [e for e in entries if e["action"] == "upload"
            and e["detail"] and "uploads/audio/" in e["detail"]]

    assert client.delete(f"/api/v1/admin/files/{file_id}",
                         headers=admin_headers).status_code == 200
    entries = _activity(client, admin_headers)
    assert _find(entries, "delete", "uploaded_files", file_id)


def test_activity_records_user_management(client, admin_headers):
    uname = f"actuser-{S}"
    r = client.post("/api/v1/admin/users", headers=admin_headers,
                    json={"username": uname, "password": "SecretPass123!",
                          "role": "editor"})
    uid = r.json()["id"]
    entries = _activity(client, admin_headers)
    created = _find(entries, "create", "users", uid)
    assert created
    # No password material ever lands in the log.
    for e in entries:
        assert "SecretPass123!" not in (e["detail"] or "")
        assert "SecretPass123!" not in (e["username"] or "")
    assert client.delete(f"/api/v1/admin/users/{uid}",
                         headers=admin_headers).status_code == 204
    entries = _activity(client, admin_headers)
    assert _find(entries, "delete", "users", uid)


def test_activity_newest_first_and_pagination(client, admin_headers):
    page1 = client.get("/api/v1/admin/activity", headers=admin_headers,
                       params={"page": 1, "per_page": 5}).json()
    assert page1["page"] == 1 and page1["per_page"] == 5
    assert len(page1["items"]) <= 5
    created = [e["created_at"] for e in page1["items"]]
    assert created == sorted(created, reverse=True)


def test_activity_requires_editor(client, reader_headers):
    assert client.get("/api/v1/admin/activity").status_code == 401
    assert client.get("/api/v1/admin/activity",
                      headers=reader_headers).status_code == 403


def test_biography_reorder(client, admin_headers):
    ids = []
    for i in (1, 2, 3):
        r = client.post("/api/v1/admin/biography", headers=admin_headers,
                        json={"chapter_no": 900 + i, "title": f"Ch-{S}-{i}",
                              "status": "published"})
        assert r.status_code == 201, r.text
        ids.append(r.json()["id"])
    # Reverse the order.
    wanted = list(reversed(ids))
    r = client.post("/api/v1/admin/biography/reorder", headers=admin_headers,
                    json={"chapter_ids": wanted})
    assert r.status_code == 200, r.text
    assert r.json()["chapter_ids"] == wanted
    # Public list honours sort_order.
    rows = client.get("/api/v1/biography",
                      params={"q": S, "per_page": 100}).json()["items"]
    got = [it["id"] for it in rows]
    assert got == wanted, got
    # Unknown id -> 404.
    r = client.post("/api/v1/admin/biography/reorder", headers=admin_headers,
                    json={"chapter_ids": [999999]})
    assert r.status_code == 404
    # Reorder is logged.
    entries = _activity(client, admin_headers)
    assert _find(entries, "reorder", "biography_chapters")


def test_stats_includes_uploaded_files(client, admin_headers):
    tag = f"stat-{S}"
    client.post("/api/v1/admin/uploads/bulk", headers=admin_headers,
                files=[("files", (f"{tag}.mp3",
                                  io.BytesIO(b"ID3" + tag.encode() +
                                             b"\x00" * 100),
                                  "audio/mpeg"))],
                data={"section": "audio"})
    body = client.get("/api/v1/admin/stats", headers=admin_headers).json()
    assert set(body["uploaded_files"]) >= {
        "total", "published", "draft", "review", "archived"}
    assert body["uploaded_files"]["total"] >= 1
    assert body["uploaded_files"]["draft"] >= 1
    assert "testimonials_pending" in body
