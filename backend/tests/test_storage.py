"""Storage abstraction tests: R2 via botocore Stubber (no network, dummy
credentials only), local backend unchanged, Range responses, validation,
storage-cap warnings, and the no-secrets-in-served-files check."""
import datetime
import io
from pathlib import Path

import pytest
from botocore.response import StreamingBody
from botocore.stub import ANY, Stubber

from app import storage as storage_mod
from app.storage import (
    LocalStorage,
    R2Storage,
    get_storage,
    key_to_logical,
    logical_to_key,
    parse_http_range,
    reset_storage,
)

# Dummy values ONLY — these appear in tests and nowhere else.
DUMMY_ACCOUNT = "testaccountid00000000000000000000"
DUMMY_KEY_ID = "TEST-ACCESS-KEY-ID-DO-NOT-USE"
DUMMY_SECRET = "TEST-SECRET-ACCESS-KEY-DO-NOT-USE-12345"
DUMMY_BUCKET = "test-bucket"
GB = 1024 ** 3


@pytest.fixture()
def r2_stub(monkeypatch):
    """An R2Storage whose boto3 client is stubbed (no network)."""
    import boto3

    client = boto3.client(
        "s3",
        endpoint_url=f"https://{DUMMY_ACCOUNT}.r2.cloudflarestorage.com",
        aws_access_key_id=DUMMY_KEY_ID,
        aws_secret_access_key=DUMMY_SECRET,
        region_name="auto",
    )
    stubber = Stubber(client)
    stubber.activate()
    r2 = R2Storage(client=client)
    monkeypatch.setattr(storage_mod, "_STORAGE", r2)
    monkeypatch.setattr(storage_mod.settings, "STORAGE_BACKEND", "r2")
    monkeypatch.setattr(storage_mod.settings, "R2_BUCKET", DUMMY_BUCKET)
    monkeypatch.setattr(storage_mod.settings, "R2_ACCOUNT_ID", DUMMY_ACCOUNT)
    monkeypatch.setattr(storage_mod.settings, "R2_ACCESS_KEY_ID", DUMMY_KEY_ID)
    monkeypatch.setattr(
        storage_mod.settings, "R2_SECRET_ACCESS_KEY", DUMMY_SECRET)
    yield r2, stubber
    stubber.assert_no_pending_responses()
    stubber.deactivate()


def _usage_response(total_bytes: int) -> dict:
    """list_objects_v2 page summing to total_bytes (one 10 GB-class object
    is unrealistic; use a single object of the requested size)."""
    return {"Contents": [{"Key": "audio/big.mp3", "Size": total_bytes}],
            "IsTruncated": False}


def _upload(client, admin_headers, upload_type, filename, content,
            mime="application/octet-stream"):
    return client.post(
        "/api/v1/uploads",
        headers=admin_headers,
        files={"file": (filename, io.BytesIO(content), mime)},
        data={"type": upload_type},
    )


# ------------------------------------------------------------ pure helpers
def test_logical_key_mapping():
    assert logical_to_key("uploads/audio/Vol-1/x.mp3") == "audio/Vol-1/x.mp3"
    assert key_to_logical("audio/Vol-1/x.mp3") == "uploads/audio/Vol-1/x.mp3"
    assert logical_to_key("audio/x.mp3") == "audio/x.mp3"  # already a key
    with pytest.raises(ValueError):
        logical_to_key("uploads/../secret")
    with pytest.raises(ValueError):
        logical_to_key("")


def test_parse_http_range():
    assert parse_http_range("bytes=0-99", 1024) == (0, 99)
    assert parse_http_range("bytes=1000-", 1024) == (1000, 1023)
    assert parse_http_range("bytes=0-", 1024) == (0, 1023)
    assert parse_http_range("bytes=-100", 1024) == (924, 1023)
    assert parse_http_range("bytes=0-9999", 1024) == (0, 1023)  # clamped
    assert parse_http_range("bytes=1024-", 1024) is None
    assert parse_http_range("bytes=500-200", 1024) is None
    assert parse_http_range("bytes=-0", 1024) is None
    assert parse_http_range("bytes=", 1024) is None
    assert parse_http_range("items=0-99", 1024) is None
    assert parse_http_range("bytes=2000-3000", 1024) is None


def test_local_backend_default(monkeypatch):
    reset_storage()
    monkeypatch.setattr(storage_mod.settings, "STORAGE_BACKEND", "local")
    assert isinstance(get_storage(), LocalStorage)


def test_r2_missing_vars_raises(monkeypatch):
    reset_storage()
    monkeypatch.setattr(storage_mod.settings, "STORAGE_BACKEND", "r2")
    for var in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID",
                "R2_SECRET_ACCESS_KEY", "R2_BUCKET"):
        monkeypatch.setattr(storage_mod.settings, var, "")
    with pytest.raises(RuntimeError, match="missing"):
        get_storage()


def test_local_put_get_roundtrip(tmp_path, monkeypatch):
    reset_storage()
    monkeypatch.setattr(storage_mod.settings, "STORAGE_BACKEND", "local")
    monkeypatch.setattr(storage_mod.settings, "UPLOAD_DIR", tmp_path)
    store = get_storage()
    src = tmp_path / "src.bin"
    src.write_bytes(bytes(range(256)) * 4)
    store.put_file(src, "audio/x.mp3", "audio/mpeg")
    assert not src.exists()  # local put moves the file into place
    obj = store.head("audio/x.mp3")
    assert obj is not None and obj.size == 1024
    assert b"".join(store.iter_bytes("audio/x.mp3", 0, 1023)) == bytes(range(256)) * 4
    assert b"".join(store.iter_bytes("audio/x.mp3", 100, 199)) == bytes(range(100, 200))
    assert store.head("audio/nope.mp3") is None
    assert store.usage_bytes() == 1024
    assert [o.key for o in store.list_objects()] == ["audio/x.mp3"]
    store.delete("audio/x.mp3")
    assert store.head("audio/x.mp3") is None


# ------------------------------------------------------------ R2 via Stubber
def test_r2_put_get_roundtrip_stub(r2_stub, tmp_path):
    r2, stubber = r2_stub
    data = bytes(range(256)) * 4
    stubber.add_response(
        "put_object", {},
        {"Bucket": DUMMY_BUCKET, "Key": "audio/x.mp3",
         "Body": ANY, "ContentType": "audio/mpeg",
         # s3transfer adds a CRC32 checksum to single-part uploads.
         "ChecksumAlgorithm": "CRC32"},
    )
    src = tmp_path / "x.mp3"
    src.write_bytes(data)
    r2.put_file(src, "audio/x.mp3", "audio/mpeg")
    assert not src.exists()  # staged temp file is consumed
    now = datetime.datetime.now(datetime.timezone.utc)
    stubber.add_response(
        "head_object",
        {"ContentLength": 1024, "ContentType": "audio/mpeg",
         "ETag": '"abc123"', "LastModified": now},
        {"Bucket": DUMMY_BUCKET, "Key": "audio/x.mp3"},
    )
    obj = r2.head("audio/x.mp3")
    assert obj is not None and obj.size == 1024
    assert obj.content_type == "audio/mpeg" and obj.etag == "abc123"
    stubber.add_response(
        "get_object",
        {"Body": StreamingBody(io.BytesIO(data[0:100]), 100),
         "ContentLength": 100},
        {"Bucket": DUMMY_BUCKET, "Key": "audio/x.mp3",
         "Range": "bytes=0-99"},
    )
    assert b"".join(r2.iter_bytes("audio/x.mp3", 0, 99)) == data[0:100]
    # head of a missing key -> None (404 from S3)
    stubber.add_client_error(
        "head_object", "404", "Not Found",
        http_status_code=404,
        expected_params={"Bucket": DUMMY_BUCKET, "Key": "audio/nope.mp3"},
    )
    assert r2.head("audio/nope.mp3") is None


def test_r2_range_responses_via_api(client, admin_headers, r2_stub):
    """Full upload -> download flow through the real API with the R2
    backend stubbed (no network): 200, 206 (open + suffix), 416."""
    r2, stubber = r2_stub
    data = bytes(range(256)) * 4  # 1024 bytes
    # Upload: capacity check (empty bucket), exists check (404), put.
    stubber.add_response("list_objects_v2", _usage_response(0),
                         {"Bucket": DUMMY_BUCKET})
    stubber.add_client_error(
        "head_object", "404", "Not Found", http_status_code=404,
        expected_params={"Bucket": DUMMY_BUCKET, "Key": ANY},
    )
    stubber.add_response(
        "put_object", {},
        {"Bucket": DUMMY_BUCKET, "Key": ANY,
         "Body": ANY, "ContentType": "audio/mpeg",
         # s3transfer adds a CRC32 checksum to single-part uploads.
         "ChecksumAlgorithm": "CRC32"},
    )
    r = _upload(client, admin_headers, "audio", "range.mp3", data, "audio/mpeg")
    assert r.status_code == 201, r.text
    url = r.json()["url"]
    assert r.json()["file_path"].startswith("uploads/audio/")
    now = datetime.datetime.now(datetime.timezone.utc)
    head_resp = {"ContentLength": 1024, "ContentType": "audio/mpeg",
                 "ETag": '"etag1"', "LastModified": now}
    # Full download (200) — iter_bytes always sends a Range header.
    stubber.add_response("head_object", head_resp,
                         {"Bucket": DUMMY_BUCKET, "Key": ANY})
    stubber.add_response(
        "get_object",
        {"Body": StreamingBody(io.BytesIO(data), 1024),
         "ContentLength": 1024},
        {"Bucket": DUMMY_BUCKET, "Key": ANY, "Range": "bytes=0-1023"},
    )
    full = client.get(url)
    assert full.status_code == 200
    assert full.headers.get("accept-ranges") == "bytes"
    assert full.content == data
    # Open-ended range (206).
    stubber.add_response("head_object", head_resp,
                         {"Bucket": DUMMY_BUCKET, "Key": ANY})
    stubber.add_response(
        "get_object",
        {"Body": StreamingBody(io.BytesIO(data[1000:]), 24),
         "ContentLength": 24},
        {"Bucket": DUMMY_BUCKET, "Key": ANY, "Range": "bytes=1000-1023"},
    )
    ranged = client.get(url, headers={"Range": "bytes=1000-"})
    assert ranged.status_code == 206
    assert ranged.headers["content-range"] == "bytes 1000-1023/1024"
    assert ranged.content == data[1000:]
    # Suffix range (206, last 100 bytes).
    stubber.add_response("head_object", head_resp,
                         {"Bucket": DUMMY_BUCKET, "Key": ANY})
    stubber.add_response(
        "get_object",
        {"Body": StreamingBody(io.BytesIO(data[924:]), 100),
         "ContentLength": 100},
        {"Bucket": DUMMY_BUCKET, "Key": ANY, "Range": "bytes=924-1023"},
    )
    tail = client.get(url, headers={"Range": "bytes=-100"})
    assert tail.status_code == 206
    assert tail.content == data[924:]
    # Unsatisfiable range (416, no get_object call).
    stubber.add_response("head_object", head_resp,
                         {"Bucket": DUMMY_BUCKET, "Key": ANY})
    bad = client.get(url, headers={"Range": "bytes=5000-"})
    assert bad.status_code == 416
    assert bad.headers["content-range"] == "bytes */1024"


def test_local_range_suffix_and_416(client, admin_headers):
    r = _upload(client, admin_headers, "audio", "sfx.mp3",
                bytes(range(256)) * 4, "audio/mpeg")
    assert r.status_code == 201
    url = r.json()["url"]
    tail = client.get(url, headers={"Range": "bytes=-100"})
    assert tail.status_code == 206
    assert tail.content == (bytes(range(256)) * 4)[924:]
    bad = client.get(url, headers={"Range": "bytes=5000-"})
    assert bad.status_code == 416
    assert bad.headers["content-range"] == "bytes */1024"


# ------------------------------------------------------------ limits + caps
def test_upload_limits_documented():
    """Per-file limits (also in DEPLOYMENT.md): audio 200 MB, video
    500 MB, PDFs 200 MB, images 20 MB."""
    from app.uploads import UPLOAD_TYPES

    assert UPLOAD_TYPES["audio"][2] == 200 * 1024 * 1024
    assert UPLOAD_TYPES["video"][2] == 500 * 1024 * 1024
    for t in ("book_pdf", "article_pdf", "biography_pdf"):
        assert UPLOAD_TYPES[t][2] == 200 * 1024 * 1024
    for t in ("cover", "testimonial_photo", "biography_photo"):
        assert UPLOAD_TYPES[t][2] == 20 * 1024 * 1024


def test_storage_cap_warning_and_full(client, admin_headers, r2_stub):
    r2, stubber = r2_stub
    # 8.5 GB of the 10 GB free allowance -> warning, not full.
    stubber.add_response("list_objects_v2", _usage_response(int(8.5 * GB)),
                         {"Bucket": DUMMY_BUCKET})
    s = client.get("/api/v1/admin/stats", headers=admin_headers)
    assert s.status_code == 200, s.text
    st = s.json()["storage"]
    assert st["backend"] == "r2"
    assert st["used_bytes"] == int(8.5 * GB)
    assert st["limit_bytes"] == 10 * GB
    assert st["used_percent"] == 85.0
    assert st["warning"] is True and st["full"] is False
    # 10.5 GB -> full; stats flag it and the next upload is rejected 413.
    # (The upload's capacity check reuses the usage cached by the stats
    # call, so only one list_objects_v2 response is needed here.)
    r2._usage_cache = None
    r2._usage_at = 0
    stubber.add_response("list_objects_v2", _usage_response(int(10.5 * GB)),
                         {"Bucket": DUMMY_BUCKET})
    s = client.get("/api/v1/admin/stats", headers=admin_headers)
    st = s.json()["storage"]
    assert st["full"] is True and st["used_percent"] == 105.0
    r = _upload(client, admin_headers, "audio", "x.mp3",
                b"ID3" + b"\x00" * 10, "audio/mpeg")
    assert r.status_code == 413
    assert "Storage is full" in r.text


def test_admin_stats_storage_block(client, admin_headers):
    """Stats storage block is consistent with the configured backend
    (local disk or R2) instead of assuming local."""
    from app.config import settings

    s = client.get("/api/v1/admin/stats", headers=admin_headers)
    assert s.status_code == 200, s.text
    st = s.json()["storage"]
    assert st["backend"] == settings.STORAGE_BACKEND
    assert isinstance(st["used_bytes"], int) and st["used_bytes"] >= 0
    if settings.STORAGE_BACKEND == "local":
        assert st["limit_bytes"] is None
        assert st["used_percent"] is None
        assert st["warning"] is False and st["full"] is False
    else:  # r2: 10 GB free allowance, flags follow the percentage
        assert st["limit_bytes"] == 10 * GB
        assert st["used_percent"] == round(st["used_bytes"] / (10 * GB) * 100, 1)
        assert st["warning"] is (st["used_percent"] >= 80)
        assert st["full"] is (st["used_percent"] >= 100)


def test_admin_manifest_endpoint(client, admin_headers):
    r = _upload(client, admin_headers, "audio", "man.mp3",
                b"ID3" + b"\x00" * 10, "audio/mpeg")
    assert r.status_code == 201
    m = client.get("/api/v1/admin/backup/manifest", headers=admin_headers)
    assert m.status_code == 200, m.text
    body = m.json()
    assert body["backend"] == "local"
    assert body["object_count"] >= 1
    assert any(o["logical_path"] == r.json()["file_path"]
               for o in body["objects"])
    assert any(f["sha256"] for f in body["database_files"])
    # The file just uploaded is present, not missing. (Other tests in
    # this file upload through the stubbed R2 backend, so their rows
    # legitimately have no local file — do not assert the list is empty.)
    assert r.json()["file_path"] not in [
        f["logical_path"] for f in body["missing_from_storage"]]
    # Non-admins cannot fetch the manifest.
    no_auth = client.get("/api/v1/admin/backup/manifest")
    assert no_auth.status_code == 401


# ------------------------------------------------------------ secret hygiene
def test_no_r2_secrets_in_served_files(monkeypatch):
    """Dummy R2 values must never appear in any served/static file
    (admin panel, frontend, Android assets, deploy configs)."""
    monkeypatch.setattr(
        storage_mod.settings, "R2_SECRET_ACCESS_KEY", DUMMY_SECRET)
    monkeypatch.setattr(
        storage_mod.settings, "R2_ACCESS_KEY_ID", DUMMY_KEY_ID)
    project = Path(__file__).resolve().parent.parent.parent
    skip_dirs = {".venv", ".git", "__pycache__", "node_modules",
                 "backups", "uploads", "tests"}
    text_exts = {".html", ".js", ".css", ".md", ".yaml", ".yml",
                 ".json", ".txt", ".py", ".xml", ".sh"}
    hits = []
    for path in project.rglob("*"):
        if not path.is_file():
            continue
        if any(part in skip_dirs for part in path.parts):
            continue
        if path.suffix.lower() not in text_exts:
            continue
        if path.name == ".env":
            continue  # real secrets live here by design (git-ignored)
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if DUMMY_SECRET in content or DUMMY_KEY_ID in content:
            hits.append(str(path))
    assert hits == []
    # The frontend must never reference R2 credentials at all.
    api_js = (project / "assets" / "js" / "api.js").read_text()
    assert "R2_" not in api_js
    # render.yaml may NAME the secret env var (sync: false, value entered
    # by the owner in the dashboard) but must never carry a value for it.
    render_yaml = (project / "deploy" / "free-render"
                   / "render.yaml").read_text()
    assert "R2_SECRET_ACCESS_KEY" in render_yaml
    assert "sync: false" in render_yaml
    assert DUMMY_SECRET not in render_yaml
    assert DUMMY_KEY_ID not in render_yaml
