"""Search + pagination tests."""
import uuid

S = uuid.uuid4().hex[:8]


def _seed(client, admin_headers):
    client.post("/api/v1/admin/audio", headers=admin_headers,
                json={"title": f"ZikrSearch-{S}", "topic": "Zikr",
                      "status": "published"})
    client.post("/api/v1/admin/books", headers=admin_headers,
                json={"title": f"ZikrSearch-{S}-Book", "author": "A",
                      "status": "published"})
    client.post("/api/v1/admin/articles", headers=admin_headers,
                json={"title": f"Other-{S}", "status": "draft"})


def test_search_grouped_results(client, admin_headers):
    _seed(client, admin_headers)
    r = client.get("/api/v1/search", params={"q": f"ZikrSearch-{S}"})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"audio", "videos", "books", "articles",
                         "testimonials", "biography"}
    assert body["audio"]["total"] >= 1
    assert body["books"]["total"] >= 1
    assert body["articles"]["total"] == 0  # the matching article is a draft
    assert body["videos"]["total"] == 0


def test_search_requires_q(client):
    assert client.get("/api/v1/search").status_code == 422


def test_pagination_envelope_and_pages(client, admin_headers):
    for i in range(5):
        client.post("/api/v1/admin/audio", headers=admin_headers,
                    json={"title": f"Page-{S}-{i}", "status": "published"})
    r = client.get("/api/v1/audio", params={"q": f"Page-{S}", "page": 2,
                                            "per_page": 2})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 5
    assert body["page"] == 2 and body["per_page"] == 2
    assert body["pages"] == 3
    assert len(body["items"]) == 2


def test_pagination_defaults_and_limits(client):
    r = client.get("/api/v1/audio", params={"per_page": 101})
    assert r.status_code == 422
    r = client.get("/api/v1/audio", params={"page": 0})
    assert r.status_code == 422
    r = client.get("/api/v1/audio")
    assert r.json()["per_page"] == 20
