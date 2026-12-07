"""Public endpoint tests: published-only visibility, envelopes, 404s."""
import uuid

SUFFIX = uuid.uuid4().hex[:8]


def _mk_audio(client, admin_headers, title, status="published"):
    r = client.post("/api/v1/admin/audio", headers=admin_headers,
                    json={"title": title, "status": status})
    assert r.status_code == 201, r.text
    return r.json()


def test_public_list_envelope(client):
    r = client.get("/api/v1/audio")
    assert r.status_code == 200
    body = r.json()
    assert {"items", "total", "page", "per_page", "pages"} <= set(body)
    assert body["page"] == 1 and body["per_page"] == 20


def test_public_never_returns_drafts(client, admin_headers):
    draft = _mk_audio(client, admin_headers, f"DraftOnly-{SUFFIX}", "draft")
    pub = _mk_audio(client, admin_headers, f"PubOnly-{SUFFIX}", "published")
    r = client.get("/api/v1/audio", params={"q": SUFFIX})
    ids = [it["id"] for it in r.json()["items"]]
    assert pub["id"] in ids
    assert draft["id"] not in ids
    # Draft detail 404s publicly; published detail works.
    assert client.get(f"/api/v1/audio/{draft['id']}").status_code == 404
    assert client.get(f"/api/v1/audio/{pub['id']}").status_code == 200


def test_public_detail_404_missing(client):
    assert client.get("/api/v1/audio/999999").status_code == 404


def test_testimonial_requires_approved(client, admin_headers):
    r = client.post("/api/v1/admin/testimonials", headers=admin_headers,
                    json={"person_name": f"T-{SUFFIX}", "text": "great",
                          "status": "published", "approved": False})
    assert r.status_code == 201
    tid = r.json()["id"]
    # Published but unapproved -> invisible publicly.
    assert client.get(f"/api/v1/testimonials/{tid}").status_code == 404
    assert tid not in [it["id"] for it in
                       client.get("/api/v1/testimonials", params={"q": SUFFIX}).json()["items"]]
    # Approve -> visible.
    r2 = client.post(f"/api/v1/testimonials/{tid}/approve", headers=admin_headers)
    assert r2.status_code == 200
    assert client.get(f"/api/v1/testimonials/{tid}").status_code == 200


def test_public_stats_counts_published_only(client, admin_headers):
    before = client.get("/api/v1/stats/public").json()["audio"]
    _mk_audio(client, admin_headers, f"StatsDraft-{SUFFIX}", "draft")
    _mk_audio(client, admin_headers, f"StatsPub-{SUFFIX}", "published")
    after = client.get("/api/v1/stats/public").json()["audio"]
    assert after == before + 1


def test_all_public_sections_list(client):
    for section in ("audio", "videos", "books", "articles",
                    "testimonials", "biography"):
        r = client.get(f"/api/v1/{section}")
        assert r.status_code == 200, section
        assert "items" in r.json()
