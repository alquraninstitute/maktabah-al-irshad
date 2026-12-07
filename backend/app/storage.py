"""Storage abstraction: local disk (dev default) or Cloudflare R2 (S3 API).

Logical file paths in the database NEVER change: 'uploads/<dir>/<rel>'.
The storage layer maps a logical path to:
  local -> a file under settings.UPLOAD_DIR
  r2    -> an object key with the 'uploads/' prefix stripped, e.g.
           'uploads/audio/Vol-1/x.mp3' -> 'audio/Vol-1/x.mp3'
Subfolders are preserved, so bulk/folder uploads keep their structure.

R2 credentials come from server-side environment variables ONLY
(R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET).
They are never written to any served file, log, or the Android app.
STORAGE_BACKEND=r2 without them raises loudly at first use, and the app
validates eagerly at startup (lifespan handler in main.py).

Free-tier guard: R2 usage is measured (ListObjectsV2, cached ~10 min) and
uploads are rejected with 413 once usage reaches the R2 free allowance
(10 GB, verified 2026-12-07 — developers.cloudflare.com/r2/pricing),
so the free allowance is never exceeded by uploads. Admin stats expose
the usage, a >=80% warning flag, and a 100% full flag.
"""
import mimetypes
import re
import time
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException, status
from starlette.responses import Response, StreamingResponse

from .config import settings

CHUNK_SIZE = 1024 * 1024  # 1 MB streaming chunks
RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)$")


def parse_http_range(header: str, size: int):
    """Parse a single Range header against a file of `size` bytes.

    Returns (start, end) inclusive, or None when the header is malformed
    or unsatisfiable (caller answers 416). Suffix ("bytes=-N") and
    open-ended ("bytes=N-") ranges are supported."""
    m = RANGE_RE.match(header.strip())
    if not m:
        return None
    start_s, end_s = m.groups()
    if start_s == "" and end_s == "":
        return None
    if start_s == "":
        n = int(end_s)
        if n == 0:
            return None
        return max(size - n, 0), size - 1
    start = int(start_s)
    if start >= size:
        return None
    end = int(end_s) if end_s else size - 1
    end = min(end, size - 1)
    if start > end:
        return None
    return start, end


def logical_to_key(file_path: str) -> str:
    """'uploads/audio/Vol-1/x.mp3' -> 'audio/Vol-1/x.mp3' (R2 object key)."""
    key = file_path.strip().lstrip("/")
    if key.startswith("uploads/"):
        key = key[len("uploads/"):]
    if not key or ".." in Path(key).parts:
        raise ValueError(f"Invalid stored path: {file_path!r}")
    return key


def key_to_logical(key: str) -> str:
    """'audio/Vol-1/x.mp3' -> 'uploads/audio/Vol-1/x.mp3' (DB path)."""
    return f"uploads/{logical_to_key(key)}"


@dataclass
class StorageObject:
    key: str
    size: int
    content_type: str | None = None
    etag: str | None = None
    last_modified: str | None = None  # ISO-8601 string


class BaseStorage:
    """Backend interface. `key` is the R2-style key (no 'uploads/' prefix)."""

    backend = "local"

    def put_file(self, tmp_path: Path, key: str, content_type: str) -> None:
        raise NotImplementedError

    def iter_bytes(self, key: str, start: int, end: int):
        raise NotImplementedError

    def head(self, key: str) -> StorageObject | None:
        raise NotImplementedError

    def delete(self, key: str) -> None:
        raise NotImplementedError

    def exists(self, key: str) -> bool:
        return self.head(key) is not None

    def usage_bytes(self) -> int | None:
        """Total stored bytes, or None when it cannot be measured."""
        raise NotImplementedError

    def list_objects(self) -> list[StorageObject]:
        raise NotImplementedError

    def fetch_to_temp(self, key: str) -> Path:
        """Download/copy the whole object to a temp file (caller deletes it).
        Used only for fail-soft ffprobe duration checks."""
        import tempfile

        suffix = Path(key).suffix
        tmp = Path(tempfile.mktemp(suffix=suffix))
        with tmp.open("wb") as out:
            for chunk in self.iter_bytes(key, 0, self.head(key).size - 1):
                out.write(chunk)
        return tmp


class LocalStorage(BaseStorage):
    backend = "local"

    def _path(self, key: str) -> Path:
        root = settings.UPLOAD_DIR.resolve()
        path = (root / key).resolve()
        if root not in path.parents and path != root:
            raise ValueError(f"Key escapes upload dir: {key!r}")
        return path

    def put_file(self, tmp_path: Path, key: str, content_type: str) -> None:
        dest = self._path(key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp_path.replace(dest)

    def iter_bytes(self, key: str, start: int, end: int):
        with self._path(key).open("rb") as f:
            f.seek(start)
            remaining = end - start + 1
            while remaining > 0:
                chunk = f.read(min(CHUNK_SIZE, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk

    def head(self, key: str) -> StorageObject | None:
        try:
            path = self._path(key)
        except ValueError:
            return None
        if not path.is_file():
            return None
        st = path.stat()
        return StorageObject(
            key=key,
            size=st.st_size,
            content_type=mimetypes.guess_type(str(path))[0],
            last_modified=_iso_mtime(st.st_mtime),
        )

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def usage_bytes(self) -> int | None:
        root = settings.UPLOAD_DIR.resolve()
        total = 0
        if not root.exists():
            return 0
        for p in root.rglob("*"):
            if p.is_file() and ".tmp" not in p.parts:
                total += p.stat().st_size
        return total

    def list_objects(self) -> list[StorageObject]:
        root = settings.UPLOAD_DIR.resolve()
        out = []
        if not root.exists():
            return out
        for p in sorted(root.rglob("*")):
            if p.is_file() and ".tmp" not in p.parts:
                rel = p.relative_to(root).as_posix()
                st = p.stat()
                out.append(StorageObject(
                    key=rel, size=st.st_size,
                    content_type=mimetypes.guess_type(str(p))[0],
                    last_modified=_iso_mtime(st.st_mtime),
                ))
        return out


def _iso_mtime(ts: float) -> str:
    import datetime

    return datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).isoformat()


class R2Storage(BaseStorage):
    backend = "r2"

    def __init__(self, client=None):
        # `client` is a test seam (botocore Stubber). Production always
        # builds the real client from server-side env vars.
        self._client = client
        self._usage_cache: int | None = None
        self._usage_at: float = 0.0

    @property
    def bucket(self) -> str:
        return settings.R2_BUCKET

    def _get_client(self):
        if self._client is None:
            import boto3
            from botocore.config import Config

            endpoint = settings.R2_ENDPOINT or (
                f"https://{settings.R2_ACCOUNT_ID}.r2.cloudflarestorage.com"
            )
            self._client = boto3.client(
                "s3",
                endpoint_url=endpoint,
                aws_access_key_id=settings.R2_ACCESS_KEY_ID,
                aws_secret_access_key=settings.R2_SECRET_ACCESS_KEY,
                region_name="auto",
                config=Config(
                    signature_version="s3v4",
                    retries={"max_attempts": 3},
                ),
            )
        return self._client

    def put_file(self, tmp_path: Path, key: str, content_type: str) -> None:
        client = self._get_client()
        with tmp_path.open("rb") as f:
            # upload_fileobj handles multipart automatically for large files.
            client.upload_fileobj(
                f, self.bucket, key,
                ExtraArgs={"ContentType": content_type},
            )
        tmp_path.unlink(missing_ok=True)
        self._usage_cache = None  # usage changed

    def iter_bytes(self, key: str, start: int, end: int):
        client = self._get_client()
        resp = client.get_object(
            Bucket=self.bucket, Key=key,
            Range=f"bytes={start}-{end}",
        )
        body = resp["Body"]
        try:
            for chunk in body.iter_chunks(chunk_size=CHUNK_SIZE):
                yield chunk
        finally:
            body.close()

    def head(self, key: str) -> StorageObject | None:
        from botocore.exceptions import ClientError

        try:
            resp = self._get_client().head_object(Bucket=self.bucket, Key=key)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in ("404", "NoSuchKey"):
                return None
            raise
        return StorageObject(
            key=key,
            size=resp["ContentLength"],
            content_type=resp.get("ContentType"),
            etag=(resp.get("ETag") or "").strip('"') or None,
            last_modified=(
                resp["LastModified"].isoformat()
                if resp.get("LastModified") is not None else None
            ),
        )

    def delete(self, key: str) -> None:
        self._get_client().delete_object(Bucket=self.bucket, Key=key)
        self._usage_cache = None

    def usage_bytes(self) -> int | None:
        now = time.monotonic()
        if (
            self._usage_cache is not None
            and now - self._usage_at < settings.R2_USAGE_CACHE_SECONDS
        ):
            return self._usage_cache
        total = 0
        paginator = self._get_client().get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self.bucket):
            for obj in page.get("Contents", []):
                total += obj.get("Size", 0)
        self._usage_cache = total
        self._usage_at = now
        return total

    def list_objects(self) -> list[StorageObject]:
        out = []
        paginator = self._get_client().get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self.bucket):
            for obj in page.get("Contents", []):
                out.append(StorageObject(
                    key=obj["Key"],
                    size=obj.get("Size", 0),
                    etag=(obj.get("ETag") or "").strip('"') or None,
                    last_modified=(
                        obj["LastModified"].isoformat()
                        if obj.get("LastModified") is not None else None
                    ),
                ))
        return out


_STORAGE: BaseStorage | None = None


def get_storage() -> BaseStorage:
    """Configured storage backend (cached). Fails loudly when
    STORAGE_BACKEND=r2 and any required R2 variable is missing — the
    values themselves are never printed."""
    global _STORAGE
    if _STORAGE is not None:
        return _STORAGE
    backend = settings.STORAGE_BACKEND
    if backend == "local":
        _STORAGE = LocalStorage()
    elif backend == "r2":
        missing = [
            name for name, value in (
                ("R2_ACCOUNT_ID", settings.R2_ACCOUNT_ID),
                ("R2_ACCESS_KEY_ID", settings.R2_ACCESS_KEY_ID),
                ("R2_SECRET_ACCESS_KEY", settings.R2_SECRET_ACCESS_KEY),
                ("R2_BUCKET", settings.R2_BUCKET),
            )
            if not value
        ]
        if missing:
            raise RuntimeError(
                "STORAGE_BACKEND=r2 but missing server-side env vars: "
                + ", ".join(missing)
                + ". Set them in the Render dashboard (never in the repo)."
            )
        _STORAGE = R2Storage()
    else:
        raise RuntimeError(
            f"Unknown STORAGE_BACKEND={backend!r} (expected 'local' or 'r2')"
        )
    return _STORAGE


def reset_storage() -> None:
    """Drop the cached backend (tests only)."""
    global _STORAGE
    _STORAGE = None


def storage_usage_summary() -> dict:
    """Usage + free-tier guard flags for the admin stats endpoint."""
    backend = settings.STORAGE_BACKEND
    storage = get_storage()
    try:
        used = storage.usage_bytes()
    except Exception:  # noqa: BLE001 - stats must never break the dashboard
        used = None
    limit = settings.R2_STORAGE_LIMIT_BYTES if backend == "r2" else None
    pct = (used / limit * 100) if (used is not None and limit) else None
    return {
        "backend": backend,
        "used_bytes": used,
        "limit_bytes": limit,
        "used_percent": round(pct, 1) if pct is not None else None,
        "warning": bool(pct is not None and pct >= 80),
        "full": bool(pct is not None and pct >= 100),
        "limit_note": (
            "R2 free allowance: 10 GB storage / month "
            "(developers.cloudflare.com/r2/pricing, verified 2026-12-07)"
            if backend == "r2"
            else "Local disk — no R2 limit applies"
        ),
    }


def check_storage_capacity() -> None:
    """Reject uploads (413) when the R2 free allowance is fully used.
    Called before any file is stored."""
    summary = storage_usage_summary()
    if summary["full"]:
        used_gb = (summary["used_bytes"] or 0) / (1024 ** 3)
        limit_gb = (summary["limit_bytes"] or 0) / (1024 ** 3)
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=(
                f"Storage is full: {used_gb:.2f} GB used of the "
                f"{limit_gb:.0f} GB R2 free allowance. Delete files or "
                f"free space before uploading."
            ),
        )


def storage_range_response(storage: BaseStorage, key: str, size: int,
                           media_type: str, range_header: str | None):
    """200 (full) / 206 (partial) / 416 (unsatisfiable) streaming response
    for a stored object. Works for both backends; bodies stream in 1 MB
    chunks (large audio/video/PDFs are never loaded fully into memory)."""
    headers = {"Accept-Ranges": "bytes"}
    if not range_header:
        return StreamingResponse(
            storage.iter_bytes(key, 0, size - 1),
            status_code=200,
            media_type=media_type,
            headers={**headers, "Content-Length": str(size)},
        )
    parsed = parse_http_range(range_header, size)
    if parsed is None:
        return Response(
            status_code=416,
            headers={"Content-Range": f"bytes */{size}"},
        )
    start, end = parsed
    length = end - start + 1
    return StreamingResponse(
        storage.iter_bytes(key, start, end),
        status_code=206,
        media_type=media_type,
        headers={
            **headers,
            "Content-Range": f"bytes {start}-{end}/{size}",
            "Content-Length": str(length),
        },
    )
