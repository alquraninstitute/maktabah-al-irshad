"""Upload validation + storage + range-aware media serving.

Files are stored on disk under backend/uploads/<type>/ with a safe generated
filename. Only the path is stored in the database — never file blobs.
"""
import mimetypes
import os
import re
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from starlette.responses import Response

from .config import settings
from .storage import (
    check_storage_capacity,
    get_storage,
    key_to_logical,
    parse_http_range,
)

MB = 1024 * 1024

# type -> (allowed extensions, allowed MIME prefixes, max bytes)
# Limits (documented in DEPLOYMENT.md): audio 200 MB, video 500 MB,
# PDFs 200 MB, images 20 MB. Enforced while streaming; oversize uploads
# are rejected with 413 before anything is stored.
UPLOAD_TYPES: dict[str, tuple[set[str], set[str], int]] = {
    "audio": ({".mp3", ".m4a", ".wav", ".ogg", ".aac"}, {"audio/"}, 200 * MB),
    "video": (
        {".mp4", ".webm", ".mov", ".mkv"},
        {"video/"},
        500 * MB,
    ),
    "book_pdf": ({".pdf"}, {"application/pdf"}, 200 * MB),
    "cover": (
        {".jpg", ".jpeg", ".png", ".webp"},
        {"image/jpeg", "image/png", "image/webp"},
        20 * MB,
    ),
    "article_pdf": ({".pdf"}, {"application/pdf"}, 200 * MB),
    "testimonial_photo": (
        {".jpg", ".jpeg", ".png", ".webp"},
        {"image/jpeg", "image/png", "image/webp"},
        20 * MB,
    ),
    "biography_photo": (
        {".jpg", ".jpeg", ".png", ".webp"},
        {"image/jpeg", "image/png", "image/webp"},
        20 * MB,
    ),
    "biography_pdf": ({".pdf"}, {"application/pdf"}, 200 * MB),
}

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


def validate_upload(upload_type: str, file: UploadFile) -> tuple[str, int]:
    """Validate type/MIME/extension/size. Returns (extension, max_bytes).

    Raises 400 for anything invalid. Size is enforced while streaming in
    store_upload() (a declared oversize is rejected before writing).
    """
    if upload_type not in UPLOAD_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown upload type: {upload_type}",
        )
    exts, mimes, max_bytes = UPLOAD_TYPES[upload_type]
    filename = file.filename or ""
    ext = Path(filename).suffix.lower()
    if ext not in exts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Extension {ext or '(none)'} not allowed for type {upload_type}",
        )
    content_type = (file.content_type or "").split(";")[0].strip().lower()
    if not any(
        content_type == m or content_type.startswith(m) for m in mimes
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"MIME type {content_type or '(none)'} not allowed for type {upload_type}",
        )
    return ext, max_bytes


def store_upload(upload_type: str, file: UploadFile, ext: str, max_bytes: int) -> dict:
    """Store a single upload on the configured storage backend.

    Stages to a temp file first (streaming + SHA-256 + size cap), probes
    audio/video duration from the staged file, then moves/uploads it to
    its final location. The returned file_path is the logical DB path
    ('uploads/<type>/<uuid><ext>') — unchanged by the backend.
    Raises 413 when the R2 free allowance is fully used."""
    check_storage_capacity()
    tmp_path, sha256, size = stage_upload(file, max_bytes)
    duration = None
    if upload_type in ("audio", "video"):
        duration = probe_duration(tmp_path)
    safe_name = f"{uuid.uuid4().hex}{ext}"
    logical = store_final_file(f"{upload_type}/{safe_name}", tmp_path,
                               file.content_type)
    return {
        "file_path": logical,
        "filename": safe_name,
        "file_size": size,
        "mime": file.content_type,
        "sha256": sha256,
        "duration_seconds": duration,
    }


def store_final_file(key_path: str, tmp_path: Path, content_type: str | None) -> str:
    """Move/upload a staged temp file to its final location on the
    configured storage backend. key_path is relative, e.g.
    'audio/<uuid>.mp3' or 'books/Vol-1/x.pdf' (no 'uploads/' prefix).
    Appends -2/-3 before the extension when the name is taken.
    Returns the logical DB path 'uploads/<key_path>'."""
    storage = get_storage()
    key = key_path
    if storage.exists(key):
        stem, suffix = Path(key).stem, Path(key).suffix
        parent = str(Path(key).parent)
        n = 2
        while True:
            candidate = (
                f"{parent}/{stem}-{n}{suffix}"
                if parent != "." else f"{stem}-{n}{suffix}"
            )
            if not storage.exists(candidate):
                key = candidate
                break
            n += 1
    storage.put_file(tmp_path, key, content_type or "application/octet-stream")
    return key_to_logical(key)


def finalize_upload(section: str, rel_path: str, tmp_path: Path,
                    content_type: str | None) -> tuple[str, str]:
    """Finalize a staged file into uploads/<section>/<rel_path> on the
    configured storage backend. Returns (logical_path, final_rel_path);
    final_rel_path may carry a -2/-3 suffix when the name was taken."""
    logical = store_final_file(
        f"{SECTION_DIRS[section]}/{rel_path}", tmp_path, content_type
    )
    prefix = f"uploads/{SECTION_DIRS[section]}/"
    return logical, logical[len(prefix):]


def validate_media_name(upload_type: str, filename: str) -> str:
    """Validate a /media/<type>/<filename> request (type + filename only,
    no existence check). Returns the storage key '<type>/<filename>'."""
    if upload_type not in UPLOAD_TYPES:
        raise HTTPException(status_code=404, detail="Unknown media type")
    clean = _SAFE_NAME.sub("", filename)
    if clean != filename or ".." in filename or "/" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    return f"{upload_type}/{filename}"


def media_path(upload_type: str, filename: str) -> Path:
    """Resolve a media file on LOCAL disk, rejecting path traversal.
    Local-backend only; the R2 path resolves through storage.head()."""
    key = validate_media_name(upload_type, filename)
    path = settings.UPLOAD_DIR / key
    if not path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return path


# ------------------------------------------------------- bulk upload support
# section -> upload types accepted for that section (validated with the same
# validators as single uploads).
SECTION_UPLOAD_TYPES: dict[str, list[str]] = {
    "audio": ["audio"],
    "video": ["video"],
    "books": ["book_pdf"],
    "articles": ["article_pdf"],
    "biography": ["biography_pdf", "biography_photo"],
    "testimonials": ["testimonial_photo"],
}
SECTIONS: set[str] = set(SECTION_UPLOAD_TYPES)

# Disk folder per section (backend/uploads/<section>/...).
SECTION_DIRS: dict[str, str] = {s: s for s in SECTIONS}


def resolve_stored_rel(section: str, rel_path: str) -> str:
    """True logical path ('uploads/<dir>/<rel>') of a file-manager row.

    Bulk-uploaded rows live at uploads/<section>/<rel_path>. Single-uploaded
    rows (POST /api/v1/uploads) live at uploads/<upload_type>/<filename>,
    where the upload type (book_pdf, article_pdf, cover, ...) differs from
    the content section recorded on the row (books, articles, ...). Probe
    the candidate locations and return the one that exists; fall back to
    the section path when none exists (storage delete is idempotent, so a
    missing file must not block deleting the row).
    """
    rel = (rel_path or "").lstrip("/")
    candidates = [f"{section}/{rel}"]
    for upload_type in SECTION_UPLOAD_TYPES.get(section, []):
        if upload_type != section:
            candidates.append(f"{upload_type}/{rel}")
    if section == "books":
        # Covers are single-upload only (no bulk section type).
        candidates.append(f"cover/{rel}")
    storage = get_storage()
    for key in candidates:
        try:
            if storage.exists(key):
                return f"uploads/{key}"
        except Exception:
            continue
    return f"uploads/{candidates[0]}"


def validate_file_for_section(section: str, file: UploadFile) -> tuple[str, str, int]:
    """Validate an upload against a bulk section. Returns
    (upload_type, extension, max_bytes). Raises 400 if no type for the
    section accepts this file's extension/MIME."""
    if section not in SECTION_UPLOAD_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown section: {section}",
        )
    filename = file.filename or ""
    ext = Path(filename).suffix.lower()
    content_type = (file.content_type or "").split(";")[0].strip().lower()
    for upload_type in SECTION_UPLOAD_TYPES[section]:
        exts, mimes, max_bytes = UPLOAD_TYPES[upload_type]
        if ext in exts and any(
            content_type == m or content_type.startswith(m) for m in mimes
        ):
            return upload_type, ext, max_bytes
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Extension {ext or '(none)'} / MIME {content_type or '(none)'} "
        f"not allowed for section {section}",
    )


def safe_rel_path(original_path: str | None, filename: str) -> str:
    """Sanitise a client-supplied relative path (e.g. "Vol-1/book.pdf") into
    a safe path inside the section folder: drops "..", empty and "." parts,
    strips unsafe characters per segment. With no usable path, the
    (sanitised) uploaded filename itself is the path; only a completely
    unusable filename falls back to a generated name."""
    parts: list[str] = []
    for raw in (original_path or "").replace("\\", "/").split("/"):
        clean = _SAFE_NAME.sub("", raw).strip(".")
        if clean and clean not in (".", ".."):
            parts.append(clean)
    if not parts:
        clean = _SAFE_NAME.sub("", filename).strip(".")
        if clean and clean not in (".", ".."):
            parts = [clean]
    if not parts:
        parts = [f"{uuid.uuid4().hex}{Path(filename).suffix.lower()}"]
    return "/".join(parts)


def hash_fileobj(fileobj, max_bytes: int) -> tuple[str, int]:
    """SHA-256 + size of a binary stream. Raises 413 over the cap.
    Leaves the stream rewound to the start."""
    import hashlib

    digest = hashlib.sha256()
    total = 0
    fileobj.seek(0)
    while True:
        chunk = fileobj.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File exceeds {max_bytes // MB} MB limit",
            )
        digest.update(chunk)
    fileobj.seek(0)
    return digest.hexdigest(), total


def stage_upload(file: UploadFile, max_bytes: int) -> tuple[Path, str, int]:
    """Stream an upload to a temp file under uploads/.tmp while hashing it.
    Returns (temp_path, sha256, size_bytes). Caller moves the temp file
    into place (or deletes it on duplicate/error). Raises 413 when the
    R2 free allowance is fully used."""
    import hashlib

    check_storage_capacity()
    tmp_dir = settings.UPLOAD_DIR / ".tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = tmp_dir / f"{uuid.uuid4().hex}.tmp"
    digest = hashlib.sha256()
    written = 0
    with tmp_path.open("wb") as out:
        while True:
            chunk = file.file.read(1024 * 1024)
            if not chunk:
                break
            written += len(chunk)
            if written > max_bytes:
                out.close()
                tmp_path.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"File exceeds {max_bytes // MB} MB limit",
                )
            digest.update(chunk)
            out.write(chunk)
    return tmp_path, digest.hexdigest(), written


def disk_path_for_stored(file_path: str) -> Path | None:
    """Resolve a stored file_path like "uploads/audio/Vol-1/x.mp3" to an
    absolute path under the upload dir. Returns None for anything outside
    the uploads tree (never follow it)."""
    if not file_path or not file_path.startswith("uploads/"):
        return None
    rel = Path(file_path[len("uploads/"):])
    root = settings.UPLOAD_DIR.resolve()
    try:
        abs_path = (root / rel).resolve()
    except (ValueError, RuntimeError):
        return None
    if root not in abs_path.parents and abs_path != root:
        return None
    return abs_path


def probe_duration(path: Path) -> int | None:
    """Duration in whole seconds of an audio/video file via ffprobe.
    Returns None (fail soft) when ffprobe is missing, the file is not a
    readable media file, or anything else goes wrong."""
    import json
    import subprocess

    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "json", str(path),
            ],
            capture_output=True, text=True, timeout=30,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None
    if result.returncode != 0:
        return None
    try:
        duration = float(json.loads(result.stdout)["format"]["duration"])
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        return None
    if duration <= 0:
        return None
    return int(duration)


class RangeFileResponse(Response):
    """File response with HTTP Range support (206 Partial Content).

    Starlette's FileResponse range behaviour varies by version, so media is
    served through this explicit implementation (verified with curl: 206).
    """

    def __init__(self, path: Path):
        self.path = path
        self.size = path.stat().st_size
        self.media_type = (
            mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        )
        super().__init__(content=None, media_type=self.media_type)

    def __call__(self, scope, receive, send):
        headers = scope.get("headers", [])
        range_header = None
        for name, value in headers:
            if name.lower() == b"range":
                range_header = value.decode("latin-1")
                break
        if range_header:
            start, end = self._parse_range(range_header)
            if start is None:
                return Response(
                    status_code=416,
                    headers={"Content-Range": f"bytes */{self.size}"},
                )(scope, receive, send)
            end = min(end if end is not None else self.size - 1, self.size - 1)
            if start > end:
                return Response(
                    status_code=416,
                    headers={"Content-Range": f"bytes */{self.size}"},
                )(scope, receive, send)
            length = end - start + 1
            with self.path.open("rb") as f:
                f.seek(start)
                body = f.read(length)
            return Response(
                content=body,
                status_code=206,
                media_type=self.media_type,
                headers={
                    "Content-Range": f"bytes {start}-{end}/{self.size}",
                    "Accept-Ranges": "bytes",
                    "Content-Length": str(length),
                },
            )(scope, receive, send)
        with self.path.open("rb") as f:
            body = f.read()
        return Response(
            content=body,
            status_code=200,
            media_type=self.media_type,
            headers={
                "Accept-Ranges": "bytes",
                "Content-Length": str(self.size),
            },
        )(scope, receive, send)

    def _parse_range(self, header: str):
        parsed = parse_http_range(header, self.size)
        if parsed is None:
            return None, None
        return parsed
