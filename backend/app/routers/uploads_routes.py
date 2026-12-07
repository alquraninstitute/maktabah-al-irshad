"""Upload endpoint (editor role)."""
from fastapi import APIRouter, Depends, File, Form, UploadFile

from ..activity import log_activity
from ..database import get_db
from ..deps import require_editor
from ..models import ContentStatus, UploadedFile, User
from ..uploads import (
    UPLOAD_TYPES,
    disk_path_for_stored,
    probe_duration,
    store_upload,
    validate_upload,
)
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/v1", tags=["uploads"])

# Single-upload type -> file-manager section (for the uploaded_files
# registry). Covers are book covers, so they live in the books section.
TYPE_TO_SECTION = {
    "audio": "audio",
    "video": "video",
    "book_pdf": "books",
    "article_pdf": "articles",
    "biography_pdf": "biography",
    "biography_photo": "biography",
    "testimonial_photo": "testimonials",
    "cover": "books",
}


@router.post("/uploads", status_code=201)
def upload_file(
    file: UploadFile = File(...),
    type: str = Form(...),
    db: Session = Depends(get_db),
    _editor: User = Depends(require_editor),
):
    ext, max_bytes = validate_upload(type, file)
    stored = store_upload(type, file, ext, max_bytes)
    # Duration for audio/video (fail soft — a non-media file just gets null).
    duration = None
    if type in ("audio", "video"):
        path = disk_path_for_stored(stored["file_path"])
        if path is not None and path.is_file():
            duration = probe_duration(path)
    # Register in the file manager so the file is visible / deletable there.
    # A re-upload of identical content is already registered — skip the
    # second row instead of failing on the unique (sha256, section) index.
    section = TYPE_TO_SECTION.get(type)
    if section is not None:
        import hashlib

        from sqlalchemy.exc import IntegrityError

        digest = hashlib.sha256()
        disk = disk_path_for_stored(stored["file_path"])
        if disk is not None and disk.is_file():
            with disk.open("rb") as f:
                for chunk in iter(lambda: f.read(1024 * 1024), b""):
                    digest.update(chunk)
        db.add(UploadedFile(
            filename=stored["filename"],
            original_path=stored["filename"],
            section=section,
            mime=stored["mime"],
            size_bytes=stored["file_size"],
            sha256=digest.hexdigest(),
            status=ContentStatus.draft,
            uploaded_by=_editor.username,
        ))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
    log_activity(db, _editor, "upload", "uploaded_files", None,
                 stored["file_path"])
    return {
        "type": type,
        "file_path": stored["file_path"],
        "filename": stored["filename"],
        "file_size": stored["file_size"],
        "mime": stored["mime"],
        "duration_seconds": duration,
        "url": f"/media/{type}/{stored['filename']}",
    }


@router.get("/uploads/types")
def upload_types(_editor: User = Depends(require_editor)):
    return {
        name: {
            "extensions": sorted(exts),
            "max_bytes": max_bytes,
            "max_mb": max_bytes // (1024 * 1024),
        }
        for name, (exts, _mimes, max_bytes) in UPLOAD_TYPES.items()
    }
