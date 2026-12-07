"""Upload validation + media serving (incl. HTTP Range 206) tests."""
import io

import pytest


def _upload(client, admin_headers, upload_type, filename, content,
            mime="application/octet-stream"):
    return client.post(
        "/api/v1/uploads",
        headers=admin_headers,
        files={"file": (filename, io.BytesIO(content), mime)},
        data={"type": upload_type},
    )


def test_upload_valid_audio(client, admin_headers):
    r = _upload(client, admin_headers, "audio", "rec.mp3",
                b"ID3" + b"\x00" * 100, "audio/mpeg")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["file_path"].startswith("uploads/audio/")
    assert body["url"].startswith("/media/audio/")
    assert body["file_size"] == 103


def test_upload_wrong_mime_rejected(client, admin_headers):
    r = _upload(client, admin_headers, "audio", "rec.mp3",
                b"not audio", "text/plain")
    assert r.status_code == 400


def test_upload_wrong_extension_rejected(client, admin_headers):
    r = _upload(client, admin_headers, "audio", "rec.exe",
                b"ID3" + b"\x00" * 10, "audio/mpeg")
    assert r.status_code == 400


def test_upload_unknown_type_rejected(client, admin_headers):
    r = _upload(client, admin_headers, "nope", "x.mp3",
                b"ID3", "audio/mpeg")
    assert r.status_code == 400


def test_upload_requires_admin(client):
    r = client.post("/api/v1/uploads",
                    files={"file": ("a.mp3", io.BytesIO(b"ID3"), "audio/mpeg")},
                    data={"type": "audio"})
    assert r.status_code == 401


def test_upload_oversized_rejected(client, admin_headers, monkeypatch):
    from app import uploads as up
    monkeypatch.setitem(up.UPLOAD_TYPES, "cover",
                        ({".jpg"}, {"image/jpeg"}, 10))  # 10-byte cap
    r = _upload(client, admin_headers, "cover", "pic.jpg",
                b"\xff\xd8" + b"\x00" * 100, "image/jpeg")
    assert r.status_code == 413


def test_media_range_request(client, admin_headers):
    r = _upload(client, admin_headers, "audio", "range.mp3",
                bytes(range(256)) * 4, "audio/mpeg")  # 1024 bytes
    assert r.status_code == 201
    url = r.json()["url"]
    full = client.get(url)
    assert full.status_code == 200
    assert full.headers.get("accept-ranges") == "bytes"
    assert len(full.content) == 1024
    ranged = client.get(url, headers={"Range": "bytes=0-99"})
    assert ranged.status_code == 206
    assert ranged.headers["content-range"] == "bytes 0-99/1024"
    assert len(ranged.content) == 100
    assert ranged.content == bytes(range(100))
    tail = client.get(url, headers={"Range": "bytes=1000-"})
    assert tail.status_code == 206
    assert len(tail.content) == 24


def test_media_404(client):
    assert client.get("/media/audio/does-not-exist.mp3").status_code == 404
    assert client.get("/media/nope/x.mp3").status_code == 404
    # Path traversal is rejected.
    assert client.get("/media/audio/..%2F..%2Fsecret").status_code in (400, 404)
