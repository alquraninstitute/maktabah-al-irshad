"""File manager: list/filter, delete rules (409/force/403), replace, unused."""
import io
import uuid

import pytest

S = uuid.uuid4().hex[:8]


def _content(tag: str) -> bytes:
    return b"ID3" + tag.encode() + b"\x00" * 500


def _bulk_audio(client, headers, tag, name=None):
    name = name or f"{tag}.mp3"
    r = client.post("/api/v1/admin/uploads/bulk", headers=headers,
                    files=[("files", (name, io.BytesIO(_content(tag)),
                                      "audio/mpeg"))],
                    data={"section": "audio"})
    assert r.status_code == 201, r.text
    res = r.json()["results"][0]
    assert res["status"] == "stored", r.text
    return res


def _publish_audio(client, headers, item_id):
    r = client.put(f"/api/v1/admin/audio/{item_id}", headers=headers,
                   json={"status": "published"})
    assert r.status_code == 200, r.text


@pytest.fixture()
def editor_headers(client, admin_headers):
    uname = f"fmed-{S}"
    r = client.post("/api/v1/admin/users", headers=admin_headers,
                    json={"username": uname, "password": "EditorPass123!",
                          "role": "editor"})
    assert r.status_code == 201, r.text
    r = client.post("/api/v1/auth/login",
                    json={"username": uname, "password": "EditorPass123!"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_file_list_filters_and_unused(client, admin_headers):
    res = _bulk_audio(client, admin_headers, f"list-{S}")
    # A single upload registers as an unused file.
    r = client.post("/api/v1/uploads", headers=admin_headers,
                    files={"file": (f"single-{S}.mp3",
                                    io.BytesIO(_content(f"single-{S}")),
                                    "audio/mpeg")},
                    data={"type": "audio"})
    assert r.status_code == 201
    single_filename = r.json()["filename"]

    # A single upload registers as an unused file (its stored filename is
    # a uuid, so find it by exact filename in the unfiltered list).
    rows = client.get("/api/v1/admin/files", headers=admin_headers,
                      params={"section": "audio", "per_page": 100}).json()
    single = [it for it in rows["items"]
              if it["filename"] == single_filename]
    assert len(single) == 1
    assert single[0]["unused"] is True
    assert single[0]["linked_id"] is None

    # The bulk-linked row shows up via search with its link info.
    rows = client.get("/api/v1/admin/files", headers=admin_headers,
                      params={"section": "audio", "search": f"list-{S}"}).json()
    assert rows["total"] == 1
    row = rows["items"][0]
    assert row["id"] == res["file_id"]
    assert row["unused"] is False
    assert row["linked_title"] == f"list-{S}"

    # type filter (MIME prefix) and sort order.
    rows = client.get("/api/v1/admin/files", headers=admin_headers,
                      params={"type": "audio/", "search": f"list-{S}",
                              "sort": "created_at_asc"}).json()
    assert rows["total"] == 1
    rows = client.get("/api/v1/admin/files", headers=admin_headers,
                      params={"type": "application/pdf",
                              "search": S}).json()
    assert rows["total"] == 0
    # Default sort is newest first; explicit asc reverses it.
    desc = client.get("/api/v1/admin/files", headers=admin_headers,
                      params={"section": "audio",
                              "per_page": 100}).json()["items"]
    asc = client.get("/api/v1/admin/files", headers=admin_headers,
                     params={"section": "audio", "per_page": 100,
                             "sort": "created_at_asc"}).json()["items"]
    assert [it["id"] for it in desc] == [it["id"] for it in reversed(asc)]
    # Bad sort value -> 400.
    assert client.get("/api/v1/admin/files", headers=admin_headers,
                      params={"sort": "bogus"}).status_code == 400


def test_file_get_404_and_forbidden(client, admin_headers, reader_headers):
    assert client.get("/api/v1/admin/files/999999",
                      headers=admin_headers).status_code == 404
    assert client.get("/api/v1/admin/files",
                      headers=reader_headers).status_code == 403


def test_delete_unused_file_removes_disk_and_row(client, admin_headers):
    from app.storage import get_storage, logical_to_key

    r = client.post("/api/v1/uploads", headers=admin_headers,
                    files={"file": (f"del-{S}.mp3",
                                    io.BytesIO(_content(f"del-{S}")),
                                    "audio/mpeg")},
                    data={"type": "audio"})
    assert r.status_code == 201, r.text
    key = logical_to_key(r.json()["file_path"])
    assert get_storage().exists(key)
    row = client.get("/api/v1/admin/files", headers=admin_headers,
                     params={"search": r.json()["filename"]}).json()["items"][0]
    assert client.delete(f"/api/v1/admin/files/{row['id']}",
                         headers=admin_headers).status_code == 200
    assert not get_storage().exists(key)
    assert client.get(f"/api/v1/admin/files/{row['id']}",
                      headers=admin_headers).status_code == 404


def test_delete_draft_linked_file_unlinks_item(client, admin_headers):
    res = _bulk_audio(client, admin_headers, f"draftlink-{S}")
    r = client.delete(f"/api/v1/admin/files/{res['file_id']}",
                      headers=admin_headers)
    assert r.status_code == 200, r.text
    # The draft item survives but its file path is cleared.
    item = client.get(f"/api/v1/admin/audio/{res['content_id']}",
                      headers=admin_headers).json()
    assert item["file_path"] is None


def test_delete_published_linked_file_blocked_then_forced(
        client, admin_headers, editor_headers):
    res = _bulk_audio(client, admin_headers, f"publink-{S}")
    _publish_audio(client, admin_headers, res["content_id"])
    # Without force -> 409 naming the published item.
    r = client.delete(f"/api/v1/admin/files/{res['file_id']}",
                      headers=admin_headers)
    assert r.status_code == 409, r.text
    assert f"publink-{S}" in r.text
    # Editor may not force-delete a published link -> 403.
    r = client.delete(f"/api/v1/admin/files/{res['file_id']}?force=true",
                      headers=editor_headers)
    assert r.status_code == 403, r.text
    # Admin with force -> deleted, item's path cleared.
    r = client.delete(f"/api/v1/admin/files/{res['file_id']}?force=true",
                      headers=admin_headers)
    assert r.status_code == 200, r.text
    item = client.get(f"/api/v1/admin/audio/{res['content_id']}",
                      headers=admin_headers).json()
    assert item["file_path"] is None


def test_replace_file_keeps_id_and_link(client, admin_headers):
    from app.storage import get_storage, logical_to_key

    res = _bulk_audio(client, admin_headers, f"repl-{S}")
    store = get_storage()
    old_key = f"audio/{res['original_path']}"
    assert store.exists(old_key)
    r = client.post(f"/api/v1/admin/files/{res['file_id']}/replace",
                    headers=admin_headers,
                    files={"file": (f"repl2-{S}.mp3",
                                    io.BytesIO(_content(f"repl2-{S}")),
                                    "audio/mpeg")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["id"] == res["file_id"]
    assert body["linked_id"] == res["content_id"]
    assert body["sha256"] != res["sha256"]
    assert body["original_path"] == f"repl2-{S}.mp3"
    assert not store.exists(old_key)
    assert store.exists(f"audio/repl2-{S}.mp3")
    item = client.get(f"/api/v1/admin/audio/{res['content_id']}",
                      headers=admin_headers).json()
    assert item["file_path"] == f"uploads/audio/repl2-{S}.mp3"
    assert store.exists(logical_to_key(item["file_path"]))


def test_replace_with_duplicate_content_rejected(client, admin_headers):
    res1 = _bulk_audio(client, admin_headers, f"repdup1-{S}")
    res2 = _bulk_audio(client, admin_headers, f"repdup2-{S}")
    # Replace file 2 with file 1's exact bytes -> 409.
    r = client.post(f"/api/v1/admin/files/{res2['file_id']}/replace",
                    headers=admin_headers,
                    files={"file": (f"copy-{S}.mp3",
                                    io.BytesIO(_content(f"repdup1-{S}")),
                                    "audio/mpeg")})
    assert r.status_code == 409, r.text
    # File 2 is unchanged.
    f = client.get(f"/api/v1/admin/files/{res2['file_id']}",
                   headers=admin_headers).json()
    assert f["sha256"] == res2["sha256"]


def test_replace_wrong_type_rejected(client, admin_headers):
    res = _bulk_audio(client, admin_headers, f"repType-{S}")
    r = client.post(f"/api/v1/admin/files/{res['file_id']}/replace",
                    headers=admin_headers,
                    files={"file": ("x.pdf", io.BytesIO(b"%PDF"),
                                    "application/pdf")})
    assert r.status_code == 400
