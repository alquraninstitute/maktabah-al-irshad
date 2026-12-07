"""Gap fixes: public testimonial submission + biography chapter photo_path."""
import uuid

SUFFIX = uuid.uuid4().hex[:8]


def test_public_testimonial_submit_flow(client, admin_headers):
    # Valid submit -> 201 with only {id, message}; no internal fields echoed.
    r = client.post("/api/v1/testimonials/submit", json={
        "name": f"Visitor-{SUFFIX}",
        "designation": "Student",
        "text": "This library is a wonderful resource for students.",
    })
    assert r.status_code == 201, r.text
    body = r.json()
    assert set(body) == {"id", "message"}
    assert isinstance(body["id"], int) and body["message"]
    tid = body["id"]

    # Stored as an unapproved draft (visible in the admin list only).
    admin_list = client.get("/api/v1/admin/testimonials", headers=admin_headers,
                            params={"q": SUFFIX}).json()["items"]
    mine = [it for it in admin_list if it["id"] == tid]
    assert len(mine) == 1
    assert mine[0]["approved"] is False
    assert mine[0]["status"] == "draft"
    assert mine[0]["person_name"] == f"Visitor-{SUFFIX}"
    assert mine[0]["designation"] == "Student"

    # Invisible publicly (list + detail) until approved.
    assert tid not in [it["id"] for it in
                       client.get("/api/v1/testimonials",
                                  params={"q": SUFFIX}).json()["items"]]
    assert client.get(f"/api/v1/testimonials/{tid}").status_code == 404

    # Admin approves -> publicly visible.
    r2 = client.post(f"/api/v1/testimonials/{tid}/approve",
                     headers=admin_headers)
    assert r2.status_code == 200
    assert r2.json()["approved"] is True
    assert r2.json()["status"] == "published"
    assert client.get(f"/api/v1/testimonials/{tid}").status_code == 200
    assert tid in [it["id"] for it in
                   client.get("/api/v1/testimonials",
                              params={"q": SUFFIX}).json()["items"]]

    # Cleanup.
    assert client.delete(f"/api/v1/admin/testimonials/{tid}",
                         headers=admin_headers).status_code == 204


def test_public_testimonial_submit_validation(client, admin_headers):
    # Missing text -> 422.
    r = client.post("/api/v1/testimonials/submit",
                    json={"name": f"V-{SUFFIX}"})
    assert r.status_code == 422
    # Missing name -> 422.
    r = client.post("/api/v1/testimonials/submit",
                    json={"text": "This text is long enough to pass."})
    assert r.status_code == 422
    # Text too short (< 10 chars) -> 422.
    r = client.post("/api/v1/testimonials/submit",
                    json={"name": f"V-{SUFFIX}", "text": "too short"})
    assert r.status_code == 422
    # Name too long (> 200 chars) -> 422.
    r = client.post("/api/v1/testimonials/submit",
                    json={"name": "x" * 201,
                          "text": "This text is long enough to pass."})
    assert r.status_code == 422
    # Designation is optional: submit without it works.
    r = client.post("/api/v1/testimonials/submit",
                    json={"name": f"V-{SUFFIX}",
                          "text": "A testimonial without a designation."})
    assert r.status_code == 201, r.text
    tid = r.json()["id"]
    assert client.delete(f"/api/v1/admin/testimonials/{tid}",
                         headers=admin_headers).status_code == 204


def test_biography_chapter_photo_path_round_trip(client, admin_headers):
    # Create with photo_path (admin create + section-path create both use
    # the same schemas); it is accepted and returned.
    r = client.post("/api/v1/admin/biography", headers=admin_headers, json={
        "chapter_no": 900 + int(SUFFIX[:4], 16) % 90,
        "title": f"PhotoCh-{SUFFIX}", "body": "body",
        "photo_path": "uploads/biography_photo/abc123.jpg",
        "sort_order": 1, "status": "published"})
    assert r.status_code == 201, r.text
    cid = r.json()["id"]
    assert r.json()["photo_path"] == "uploads/biography_photo/abc123.jpg"

    # Public detail includes photo_path.
    pub = client.get(f"/api/v1/biography/{cid}")
    assert pub.status_code == 200
    assert pub.json()["photo_path"] == "uploads/biography_photo/abc123.jpg"

    # Update photo_path via admin PUT.
    r2 = client.put(f"/api/v1/admin/biography/{cid}", headers=admin_headers,
                    json={"photo_path": "uploads/biography_photo/def456.png"})
    assert r2.status_code == 200
    assert r2.json()["photo_path"] == "uploads/biography_photo/def456.png"

    # Cleanup.
    assert client.delete(f"/api/v1/admin/biography/{cid}",
                         headers=admin_headers).status_code == 204
