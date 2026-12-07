"""Bulk upload: stores files, auto-creates draft items, dedupes, duration."""
import io
import shutil
import subprocess
import uuid
from pathlib import Path

import pytest

from app.config import settings
from app.storage import get_storage, logical_to_key

S = uuid.uuid4().hex[:8]

PDF = b"%PDF-1.4 fake pdf content " + b"x" * 200
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 100


def _content(tag: str) -> bytes:
    """Fake MP3 bytes, unique per tag so duplicate detection is only
    triggered deliberately inside a single test."""
    return b"ID3" + tag.encode() + b"\x00" * 500


def _bulk(client, headers, section, files, paths=None):
    data = {"section": section}
    if paths:
        data["original_paths"] = paths
    return client.post("/api/v1/admin/uploads/bulk", headers=headers,
                       files=files, data=data)


def _mp3_file(name="bayan.mp3", tag="bayan"):
    return ("files", (name, io.BytesIO(_content(tag)), "audio/mpeg"))


_freq = [440]


@pytest.fixture()
def real_mp3(tmp_path):
    """A tiny real 1-second MP3 (ffmpeg) for duration extraction.
    Frequency varies per call so each file has unique bytes (bulk
    duplicate detection keys on content)."""
    _freq[0] += 7
    out = tmp_path / "one.mp3"
    r = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
         "-i", f"sine=frequency={_freq[0]}:duration=1", "-q:a", "9",
         str(out)],
        capture_output=True, text=True, timeout=60,
    )
    if r.returncode != 0 or not out.exists():
        pytest.skip(f"ffmpeg could not generate a test MP3: {r.stderr}")
    return out.read_bytes()


def test_bulk_audio_creates_draft_item(client, admin_headers):
    r = _bulk(client, admin_headers, "audio",
              [_mp3_file(f"dars1-{S}.mp3", f"dars1-{S}")])
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["section"] == "audio"
    assert body["stored"] == 1 and body["duplicates"] == 0 and body["errors"] == 0
    res = body["results"][0]
    assert res["status"] == "stored"
    assert res["file_id"] and res["content_id"] and res["content_type"] == "audio"
    assert res["sha256"] and res["size"] == len(_content(f"dars1-{S}"))
    # The auto-created item is a DRAFT and is not publicly visible.
    item = client.get(f"/api/v1/admin/audio/{res['content_id']}",
                      headers=admin_headers).json()
    assert item["title"] == f"dars1-{S}" and item["status"] == "draft"
    assert item["file_path"] == f"uploads/audio/dars1-{S}.mp3"
    pub = client.get("/api/v1/audio", params={"q": f"dars1-{S}"}).json()
    assert pub["total"] == 0
    # File exists in the configured storage backend (local disk or R2),
    # with the right size, and is registered in the file manager.
    store = get_storage()
    key = logical_to_key(item["file_path"])
    assert store.exists(key)
    assert store.head(key).size == len(_content(f"dars1-{S}"))
    f = client.get(f"/api/v1/admin/files/{res['file_id']}",
                   headers=admin_headers).json()
    assert f["section"] == "audio" and f["linked_type"] == "audio"
    assert f["linked_id"] == res["content_id"] and f["unused"] is False


def test_bulk_books_preserves_subfolders(client, admin_headers):
    r = _bulk(client, admin_headers, "books",
              [("files", (f"kitab-{S}.pdf", io.BytesIO(PDF), "application/pdf"))],
              paths=[f"Vol-1/kitab-{S}.pdf"])
    assert r.status_code == 201, r.text
    res = r.json()["results"][0]
    assert res["status"] == "stored"
    assert res["original_path"] == f"Vol-1/kitab-{S}.pdf"
    assert res["content_type"] == "book"
    # File exists in the configured storage backend (local disk or R2),
    # under its preserved subfolder key, with the right size.
    store = get_storage()
    key = "books/Vol-1/kitab-{}.pdf".format(S)
    assert store.exists(key)
    assert store.head(key).size == len(PDF)
    book = client.get(f"/api/v1/admin/books/{res['content_id']}",
                      headers=admin_headers).json()
    assert book["title"] == f"kitab-{S}" and book["status"] == "draft"
    assert len(book["volumes"]) == 1
    assert book["volumes"][0]["volume_no"] == 1
    assert book["volumes"][0]["file_path"] == f"uploads/books/Vol-1/kitab-{S}.pdf"
    # Served via the bulk media route.
    media = client.get(f"/media/files/books/Vol-1/kitab-{S}.pdf")
    assert media.status_code == 200 and media.content == PDF


def test_bulk_duplicate_detection(client, admin_headers):
    files = [_mp3_file(f"dup-{S}.mp3", f"dup-{S}")]
    r1 = _bulk(client, admin_headers, "audio", files)
    assert r1.json()["results"][0]["status"] == "stored"
    # Same bytes, different filename -> still a duplicate (same sha256).
    r2 = _bulk(client, admin_headers, "audio",
               [_mp3_file(f"other-name-{S}.mp3", f"dup-{S}")])
    assert r2.status_code == 201, r2.text
    body = r2.json()
    assert body["duplicates"] == 1 and body["stored"] == 0
    res = body["results"][0]
    assert res["status"] == "duplicate"
    assert res["file_id"] == r1.json()["results"][0]["file_id"]
    # Only one AudioItem was created for that content.
    rows = client.get("/api/v1/admin/audio", headers=admin_headers,
                      params={"q": f"dup-{S}"}).json()["items"]
    assert len(rows) == 1


def test_bulk_mixed_valid_invalid(client, admin_headers):
    r = _bulk(client, admin_headers, "audio", [
        _mp3_file(f"good-{S}.mp3", f"good-{S}"),
        ("files", ("bad.exe", io.BytesIO(b"MZ"), "application/octet-stream")),
        ("files", ("alsobad.txt", io.BytesIO(b"hi"), "text/plain")),
    ])
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["stored"] == 1 and body["errors"] == 2
    assert body["results"][0]["status"] == "stored"
    assert body["results"][1]["status"] == "error"
    assert body["results"][2]["status"] == "error"
    assert body["results"][1]["message"]


def test_bulk_testimonials_store_only(client, admin_headers):
    r = _bulk(client, admin_headers, "testimonials",
              [("files", (f"photo-{S}.jpg", io.BytesIO(JPG), "image/jpeg"))])
    assert r.status_code == 201, r.text
    res = r.json()["results"][0]
    assert res["status"] == "stored"
    assert res["content_id"] is None and res["content_type"] is None
    f = client.get(f"/api/v1/admin/files/{res['file_id']}",
                   headers=admin_headers).json()
    assert f["linked_id"] is None and f["unused"] is True


def test_bulk_articles_and_biography(client, admin_headers):
    r = _bulk(client, admin_headers, "articles",
              [("files", (f"mazmoon-{S}.pdf", io.BytesIO(PDF),
                          "application/pdf"))])
    res = r.json()["results"][0]
    assert res["status"] == "stored" and res["content_type"] == "article"
    art = client.get(f"/api/v1/admin/articles/{res['content_id']}",
                     headers=admin_headers).json()
    assert art["pdf_path"] == f"uploads/articles/mazmoon-{S}.pdf"

    r = _bulk(client, admin_headers, "biography",
              [("files", (f"attach-{S}.pdf", io.BytesIO(PDF),
                          "application/pdf"))])
    res = r.json()["results"][0]
    assert res["status"] == "stored"
    assert res["content_type"] == "biography_attachment"
    att = client.get(
        f"/api/v1/admin/biography-attachments/{res['content_id']}",
        headers=admin_headers).json()
    assert att["file_path"] == f"uploads/biography/attach-{S}.pdf"


def test_bulk_unknown_section_rejected(client, admin_headers):
    r = _bulk(client, admin_headers, "nope", [_mp3_file()])
    assert r.status_code == 400


def test_bulk_requires_editor(client, reader_headers):
    r = _bulk(client, reader_headers, "audio", [_mp3_file()])
    assert r.status_code == 403
    assert _bulk(client, None, "audio", [_mp3_file()]).status_code == 401


def test_bulk_duration_extraction(client, admin_headers, real_mp3):
    r = _bulk(client, admin_headers, "audio",
              [("files", (f"real-{S}.mp3", io.BytesIO(real_mp3),
                          "audio/mpeg"))])
    assert r.status_code == 201, r.text
    res = r.json()["results"][0]
    assert res["status"] == "stored"
    item = client.get(f"/api/v1/admin/audio/{res['content_id']}",
                      headers=admin_headers).json()
    assert item["duration_seconds"] is not None
    assert 0 < item["duration_seconds"] <= 3


def test_single_upload_duration_and_registration(client, admin_headers,
                                                 real_mp3):
    r = client.post("/api/v1/uploads", headers=admin_headers,
                    files={"file": (f"single-{S}.mp3", io.BytesIO(real_mp3),
                                    "audio/mpeg")},
                    data={"type": "audio"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["duration_seconds"] is not None
    assert 0 < body["duration_seconds"] <= 3
    # Registered in the file manager as an unused file (look it up by the
    # stored UUID filename returned by the upload).
    rows = client.get("/api/v1/admin/files", headers=admin_headers,
                      params={"search": body["filename"]}).json()["items"]
    assert len(rows) == 1 and rows[0]["unused"] is True


def test_probe_duration_fails_soft(tmp_path):
    from app.uploads import probe_duration

    assert probe_duration(Path("/nonexistent/file.mp3")) is None
    fake = tmp_path / "fake.mp3"
    fake.write_bytes(b"ID3" + b"\x00" * 100)
    assert probe_duration(fake) is None


def test_admin_create_audio_duration_from_file(client, admin_headers, real_mp3):
    r = client.post("/api/v1/uploads", headers=admin_headers,
                    files={"file": (f"dur-{S}.mp3", io.BytesIO(real_mp3),
                                    "audio/mpeg")},
                    data={"type": "audio"})
    file_path = r.json()["file_path"]
    r = client.post("/api/v1/admin/audio", headers=admin_headers,
                    json={"title": f"Dur-{S}", "file_path": file_path,
                          "status": "draft"})
    assert r.status_code == 201, r.text
    assert r.json()["duration_seconds"] is not None
    assert 0 < r.json()["duration_seconds"] <= 3


@pytest.fixture(scope="module", autouse=True)
def _cleanup_bulk_dirs():
    yield
    for section in ("audio", "books", "articles", "biography", "testimonials"):
        d = settings.UPLOAD_DIR / section
        # Only remove files this module created (unique S-suffixed names);
        # leave anything else alone.
        if d.is_dir():
            for p in d.rglob("*"):
                if p.is_file() and S in p.name:
                    p.unlink(missing_ok=True)
            for sub in sorted(d.rglob("*"), reverse=True):
                if sub.is_dir() and not any(sub.iterdir()):
                    sub.rmdir()
    # Same cleanup through the storage layer, so files uploaded to R2
    # (which never touch local disk) are removed too. Only this run's
    # unique S-suffixed keys are deleted.
    try:
        store = get_storage()
        for obj in store.list_objects():
            if S in obj.key:
                store.delete(obj.key)
    except Exception:  # noqa: BLE001 - teardown must not fail the module
        pass
