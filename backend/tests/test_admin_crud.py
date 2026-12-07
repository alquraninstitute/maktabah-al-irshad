"""Admin CRUD tests for every section + volumes + moderation + stats."""
import uuid

S = uuid.uuid4().hex[:8]


def test_audio_crud(client, admin_headers):
    r = client.post("/api/v1/admin/audio", headers=admin_headers,
                    json={"title": f"Audio-{S}", "topic": "Seerat",
                          "duration_seconds": 123, "status": "draft"})
    assert r.status_code == 201
    item = r.json()
    assert item["status"] == "draft"
    # Admin list with ?status= sees the draft.
    rows = client.get("/api/v1/admin/audio", headers=admin_headers,
                      params={"status": "draft", "q": S}).json()["items"]
    assert any(it["id"] == item["id"] for it in rows)
    # Update + single GET.
    r = client.put(f"/api/v1/admin/audio/{item['id']}", headers=admin_headers,
                   json={"title": f"Audio2-{S}", "status": "published"})
    assert r.status_code == 200 and r.json()["title"] == f"Audio2-{S}"
    assert client.get(f"/api/v1/admin/audio/{item['id']}",
                      headers=admin_headers).status_code == 200
    # Delete.
    assert client.delete(f"/api/v1/admin/audio/{item['id']}",
                         headers=admin_headers).status_code == 204
    assert client.get(f"/api/v1/admin/audio/{item['id']}",
                      headers=admin_headers).status_code == 404


def test_video_crud(client, admin_headers):
    r = client.post("/api/v1/admin/videos", headers=admin_headers,
                    json={"title": f"Video-{S}", "stream_url": "https://example.invalid/v",
                          "status": "published"})
    assert r.status_code == 201
    vid = r.json()["id"]
    assert client.put(f"/api/v1/admin/videos/{vid}", headers=admin_headers,
                      json={"title": f"Video2-{S}"}).status_code == 200
    assert client.delete(f"/api/v1/admin/videos/{vid}",
                         headers=admin_headers).status_code == 204


def test_book_and_volumes_crud(client, admin_headers):
    r = client.post("/api/v1/admin/books", headers=admin_headers,
                    json={"title": f"Book-{S}", "author": "Author X",
                          "status": "published"})
    assert r.status_code == 201
    book = r.json()
    assert book["volumes"] == []
    v = client.post(f"/api/v1/admin/books/{book['id']}/volumes",
                    headers=admin_headers,
                    json={"volume_no": 1, "title": "Vol 1", "pages": 100})
    assert v.status_code == 201
    vol_id = v.json()["id"]
    # Public book detail includes the volume.
    detail = client.get(f"/api/v1/books/{book['id']}").json()
    assert len(detail["volumes"]) == 1
    assert detail["volumes"][0]["volume_no"] == 1
    # Duplicate volume_no -> 409.
    assert client.post(f"/api/v1/admin/books/{book['id']}/volumes",
                       headers=admin_headers,
                       json={"volume_no": 1, "title": "Dup"}).status_code == 409
    # Update + delete volume.
    assert client.put(f"/api/v1/admin/volumes/{vol_id}", headers=admin_headers,
                      json={"pages": 120}).status_code == 200
    assert client.delete(f"/api/v1/admin/volumes/{vol_id}",
                         headers=admin_headers).status_code == 204
    # Volume on missing book -> 404.
    assert client.post("/api/v1/admin/books/999999/volumes",
                       headers=admin_headers,
                       json={"volume_no": 1, "title": "x"}).status_code == 404
    assert client.delete(f"/api/v1/admin/books/{book['id']}",
                         headers=admin_headers).status_code == 204


def test_article_crud_and_filters(client, admin_headers):
    r = client.post("/api/v1/admin/articles", headers=admin_headers,
                    json={"title": f"Art-{S}", "category": "Tareekh",
                          "source": "Monthly", "status": "published"})
    assert r.status_code == 201
    aid = r.json()["id"]
    assert client.put(f"/api/v1/admin/articles/{aid}", headers=admin_headers,
                      json={"category": "Seerat"}).status_code == 200
    rows = client.get("/api/v1/admin/articles", headers=admin_headers,
                      params={"category": "Seerat", "q": S}).json()["items"]
    assert any(it["id"] == aid for it in rows)
    assert client.delete(f"/api/v1/admin/articles/{aid}",
                         headers=admin_headers).status_code == 204


def test_testimonial_approve_reject(client, admin_headers):
    r = client.post("/api/v1/admin/testimonials", headers=admin_headers,
                    json={"person_name": f"P-{S}", "text": "mashallah",
                          "status": "review"})
    assert r.status_code == 201
    tid = r.json()["id"]
    approved = client.post(f"/api/v1/testimonials/{tid}/approve",
                           headers=admin_headers)
    assert approved.status_code == 200
    assert approved.json()["approved"] is True
    assert approved.json()["status"] == "published"
    rejected = client.post(f"/api/v1/testimonials/{tid}/reject",
                           headers=admin_headers)
    assert rejected.status_code == 200
    assert rejected.json()["approved"] is False
    assert rejected.json()["status"] == "archived"
    assert client.delete(f"/api/v1/admin/testimonials/{tid}",
                         headers=admin_headers).status_code == 204


def test_biography_crud(client, admin_headers):
    r = client.post("/api/v1/admin/biography", headers=admin_headers,
                    json={"chapter_no": 900 + int(S[:4], 16) % 90,
                          "title": f"Ch-{S}", "body": "body text",
                          "sort_order": 1, "status": "published"})
    assert r.status_code == 201
    cid = r.json()["id"]
    assert client.put(f"/api/v1/admin/biography/{cid}", headers=admin_headers,
                      json={"title": f"Ch2-{S}"}).status_code == 200
    a = client.post("/api/v1/admin/biography-attachments", headers=admin_headers,
                    json={"title": f"Att-{S}", "status": "published"})
    assert a.status_code == 201
    att_id = a.json()["id"]
    assert client.delete(f"/api/v1/admin/biography-attachments/{att_id}",
                         headers=admin_headers).status_code == 204
    assert client.delete(f"/api/v1/admin/biography/{cid}",
                         headers=admin_headers).status_code == 204


def test_admin_write_requires_auth(client):
    r = client.post("/api/v1/admin/audio",
                    json={"title": "NoAuth", "status": "draft"})
    assert r.status_code == 401
    r = client.post("/api/v1/audio", json={"title": "NoAuth", "status": "draft"})
    assert r.status_code == 401


def test_admin_write_forbidden_for_reader(client, reader_headers):
    r = client.post("/api/v1/admin/audio", headers=reader_headers,
                    json={"title": "Reader", "status": "draft"})
    assert r.status_code == 403


def test_create_validation_422(client, admin_headers):
    r = client.post("/api/v1/admin/audio", headers=admin_headers,
                    json={"status": "draft"})  # missing title
    assert r.status_code == 422
    r = client.post("/api/v1/admin/audio", headers=admin_headers,
                    json={"title": "x", "status": "bogus"})
    assert r.status_code == 422


def test_admin_stats_shape(client, admin_headers):
    r = client.get("/api/v1/admin/stats", headers=admin_headers)
    assert r.status_code == 200
    body = r.json()
    for key in ("audio", "videos", "books", "articles", "testimonials",
                "biography_chapters", "biography_attachments"):
        assert set(body[key]) >= {"total", "published", "draft", "review", "archived"}
    assert "testimonials_pending" in body and "users" in body
