"""Bulk upload + file manager (editor role).

Bulk upload stores files under backend/uploads/<section>/ preserving
client-supplied subfolders (original_path), registers each file in
uploaded_files, and auto-creates a Draft content item linked to it
(except testimonials, which are text submissions — the file is stored
only). Duplicate content (same SHA-256 in the same section) is never
stored twice.
"""
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..activity import log_activity
from ..database import get_db
from ..deps import pagination, require_editor
from ..models import (
    Article,
    AudioItem,
    BiographyAttachment,
    BiographyChapter,
    Book,
    BookVolume,
    ContentStatus,
    Testimonial,
    UploadedFile,
    User,
    VideoItem,
)
from ..schemas import (
    BulkFileResult,
    BulkUploadResponse,
    UploadedFileOut,
    page_envelope,
)
from ..uploads import (
    SECTIONS,
    SECTION_UPLOAD_TYPES,
    finalize_upload,
    probe_duration,
    resolve_stored_rel,
    safe_rel_path,
    stage_upload,
    validate_file_for_section,
)
from ..storage import get_storage, logical_to_key
from .crud import get_or_404

router = APIRouter(prefix="/api/v1", tags=["admin-files"])
Editor = Depends(require_editor)

# linked_type -> (model, file-path field on that model). Books keep the file
# on their BookVolume rows; the UploadedFile links to the Book itself.
LINKED_MODELS: dict[str, tuple[type, str | None]] = {
    "audio": (AudioItem, "file_path"),
    "video": (VideoItem, "file_path"),
    "book": (Book, None),
    "article": (Article, "pdf_path"),
    "testimonial": (Testimonial, "photo_path"),
    "biography_chapter": (BiographyChapter, "photo_path"),
    "biography_attachment": (BiographyAttachment, "file_path"),
}


def _stored_rel(section: str, rel_path: str) -> str:
    return f"uploads/{section}/{rel_path}"


def _resolve_stored_rel(row: UploadedFile) -> str:
    """True logical path ('uploads/<dir>/<rel>') of a file-manager row.

    Shared resolver lives in uploads.py (bulk rows live under the section
    dir, single-upload rows under the upload-type dir); see
    resolve_stored_rel() there. Falls back to the section path when the
    file exists in neither place.
    """
    return resolve_stored_rel(row.section, row.original_path or row.filename)


def _storage_key(row: UploadedFile) -> str:
    """R2/local storage key for a file-manager row."""
    return logical_to_key(_resolve_stored_rel(row))


def _linked_row(db: Session, linked_type: str | None, linked_id: int | None):
    if not linked_type or linked_id is None:
        return None
    entry = LINKED_MODELS.get(linked_type)
    if entry is None:
        return None
    return db.get(entry[0], linked_id)


def _enrich(db: Session, row: UploadedFile) -> UploadedFileOut:
    out = UploadedFileOut.model_validate(row, from_attributes=True)
    out.unused = row.linked_id is None
    # Resolved logical path, so the admin UI can preview/download the
    # file (single-upload rows live under the upload-type dir, bulk rows
    # under the section dir — see resolve_stored_rel).
    out.file_path = _resolve_stored_rel(row)
    linked = _linked_row(db, row.linked_type, row.linked_id)
    if linked is not None:
        out.linked_title = getattr(linked, "title", None) or getattr(
            linked, "person_name", None
        )
        linked_status = getattr(linked, "status", None)
        out.linked_status = linked_status.value if linked_status else None
    return out


def _clear_linked_path(db: Session, row: UploadedFile, linked) -> None:
    """Clear the file path on the linked content item so it no longer
    points at a deleted file."""
    stored = _resolve_stored_rel(row)
    _model, field = LINKED_MODELS.get(row.linked_type or "", (None, None))
    if field and linked is not None:
        if getattr(linked, field, None) == stored:
            setattr(linked, field, None)
    if row.linked_type == "book" and linked is not None:
        for volume in (
            db.query(BookVolume)
            .filter(BookVolume.book_id == linked.id)
            .all()
        ):
            if volume.file_path == stored:
                volume.file_path = None


def _create_draft_content(
    db: Session, section: str, title: str, stored_rel: str,
    size: int, mime: str | None, disk_path: Path | None = None,
    duration_seconds: int | None = None,
) -> tuple[str | None, int | None]:
    """Auto-create the Draft content item for a bulk-uploaded file.
    Returns (linked_type, linked_id). Testimonials create no item.
    duration_seconds (probed from the staged temp file) wins; otherwise
    the disk path is probed (local backend only, fail soft)."""
    if section == "audio":
        item = AudioItem(title=title, file_path=stored_rel, file_size=size,
                         mime=mime, status=ContentStatus.draft)
        db.add(item)
        db.flush()
        duration = duration_seconds
        if duration is None and disk_path is not None:
            duration = probe_duration(disk_path)
        if duration is not None:
            item.duration_seconds = duration
        return "audio", item.id
    if section == "video":
        item = VideoItem(title=title, file_path=stored_rel, file_size=size,
                         mime=mime, status=ContentStatus.draft)
        db.add(item)
        db.flush()
        duration = duration_seconds
        if duration is None and disk_path is not None:
            duration = probe_duration(disk_path)
        if duration is not None:
            item.duration_seconds = duration
        return "video", item.id
    if section == "books":
        book = Book(title=title, status=ContentStatus.draft)
        db.add(book)
        db.flush()
        volume = BookVolume(book_id=book.id, volume_no=1, title=title,
                            file_path=stored_rel, file_size=size, mime=mime)
        db.add(volume)
        return "book", book.id
    if section == "articles":
        item = Article(title=title, pdf_path=stored_rel,
                       status=ContentStatus.draft)
        db.add(item)
        db.flush()
        return "article", item.id
    if section == "biography":
        item = BiographyAttachment(title=title, file_path=stored_rel,
                                   file_size=size, mime=mime,
                                   status=ContentStatus.draft)
        db.add(item)
        db.flush()
        return "biography_attachment", item.id
    # testimonials: file stored only, no content item.
    return None, None


def _bulk_one(
    db: Session, section: str, file: UploadFile,
    original_path: str | None, user: User,
) -> BulkFileResult:
    filename = file.filename or "upload"
    stem = Path(filename).stem or filename
    try:
        _upload_type, _ext, max_bytes = validate_file_for_section(section, file)
    except HTTPException as exc:
        return BulkFileResult(filename=filename,
                              original_path=original_path or filename,
                              status="error", message=str(exc.detail))
    try:
        tmp_path, sha256, size = stage_upload(file, max_bytes)
    except HTTPException as exc:
        return BulkFileResult(filename=filename,
                              original_path=original_path or filename,
                              status="error", sha256=None,
                              message=str(exc.detail))
    existing = (
        db.query(UploadedFile)
        .filter(UploadedFile.sha256 == sha256,
                UploadedFile.section == section)
        .first()
    )
    if existing is not None:
        tmp_path.unlink(missing_ok=True)
        return BulkFileResult(
            filename=filename, original_path=existing.original_path,
            status="duplicate", file_id=existing.id,
            content_id=existing.linked_id, content_type=existing.linked_type,
            sha256=sha256, size=existing.size_bytes,
            message="Same content already uploaded in this section",
        )
    rel_path = safe_rel_path(original_path, filename)
    # Probe duration from the staged temp file BEFORE it is finalised
    # (the final location may be R2, not local disk).
    duration = None
    if section in ("audio", "video"):
        duration = probe_duration(tmp_path)
    stored_rel, rel_path = finalize_upload(
        section, rel_path, tmp_path, file.content_type
    )
    row = UploadedFile(
        filename=Path(rel_path).name,
        original_path=rel_path,
        section=section,
        mime=file.content_type,
        size_bytes=size,
        sha256=sha256,
        status=ContentStatus.draft,
        uploaded_by=user.username,
    )
    db.add(row)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        get_storage().delete(logical_to_key(stored_rel))
        existing = (
            db.query(UploadedFile)
            .filter(UploadedFile.sha256 == sha256,
                    UploadedFile.section == section)
            .first()
        )
        return BulkFileResult(
            filename=filename, original_path=existing.original_path if existing else rel_path,
            status="duplicate",
            file_id=existing.id if existing else None,
            content_id=existing.linked_id if existing else None,
            content_type=existing.linked_type if existing else None,
            sha256=sha256, size=size,
            message="Same content already uploaded in this section",
        )
    linked_type, linked_id = _create_draft_content(
        db, section, stem, stored_rel, size, file.content_type, None,
        duration_seconds=duration,
    )
    row.linked_type = linked_type
    row.linked_id = linked_id
    db.commit()
    db.refresh(row)
    return BulkFileResult(
        filename=row.filename, original_path=row.original_path,
        status="stored", file_id=row.id, content_id=linked_id,
        content_type=linked_type, sha256=sha256, size=size,
    )


# ------------------------------------------------------------ bulk upload
@router.post("/admin/uploads/bulk", response_model=BulkUploadResponse,
             status_code=201)
def bulk_upload(
    section: str = Form(...),
    files: list[UploadFile] = File(...),
    original_paths: list[str] | None = Form(None),
    db: Session = Depends(get_db),
    _editor: User = Editor,
):
    if section not in SECTIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown section: {section}. Valid sections: {sorted(SECTIONS)}",
        )
    results = [
        _bulk_one(
            db, section, f,
            original_paths[i] if original_paths and i < len(original_paths) else None,
            _editor,
        )
        for i, f in enumerate(files)
    ]
    stored = sum(1 for r in results if r.status == "stored")
    duplicates = sum(1 for r in results if r.status == "duplicate")
    errors = sum(1 for r in results if r.status == "error")
    log_activity(
        db, _editor, "upload", "uploaded_files", None,
        f"bulk upload section={section}: {stored} stored, "
        f"{duplicates} duplicates, {errors} errors",
    )
    return BulkUploadResponse(section=section, results=results,
                              stored=stored, duplicates=duplicates,
                              errors=errors)


# ------------------------------------------------------------ file manager
@router.get("/admin/files")
def list_files(
    db: Session = Depends(get_db),
    _editor: User = Editor,
    page_per: tuple[int, int] = Depends(pagination),
    section: str | None = Query(None),
    type: str | None = Query(None, description="MIME prefix, e.g. audio/ or pdf"),
    search: str | None = Query(None, description="Filename substring"),
    sort: str = Query("created_at_desc"),
):
    page, per_page = page_per
    query = db.query(UploadedFile)
    if section:
        query = query.filter(UploadedFile.section == section)
    if type:
        t = type.strip().lower()
        if "/" in t:
            query = query.filter(UploadedFile.mime.startswith(t))
        else:
            query = query.filter(
                or_(UploadedFile.mime.ilike(f"%{t}%"),
                    UploadedFile.filename.ilike(f"%.{t}"))
            )
    if search:
        query = query.filter(UploadedFile.filename.ilike(f"%{search}%"))
    norm = sort.strip().lower().replace(" ", "_")
    if norm in ("created_at_asc",):
        query = query.order_by(UploadedFile.created_at.asc(),
                               UploadedFile.id.asc())
    elif norm in ("created_at_desc", "created_at", "-created_at"):
        query = query.order_by(UploadedFile.created_at.desc(),
                               UploadedFile.id.desc())
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="sort must be created_at_asc or created_at_desc",
        )
    total = query.count()
    rows = query.offset((page - 1) * per_page).limit(per_page).all()
    items = [_enrich(db, r) for r in rows]
    return page_envelope(items, total, page, per_page)


@router.get("/admin/files/{file_id}", response_model=UploadedFileOut)
def get_file(
    file_id: int,
    db: Session = Depends(get_db),
    _editor: User = Editor,
):
    return _enrich(db, get_or_404(db, UploadedFile, file_id))


@router.delete("/admin/files/{file_id}")
def delete_file(
    file_id: int,
    force: bool = Query(False),
    db: Session = Depends(get_db),
    _editor: User = Editor,
):
    row = get_or_404(db, UploadedFile, file_id)
    linked = _linked_row(db, row.linked_type, row.linked_id)
    linked_status = getattr(linked, "status", None) if linked is not None else None
    if linked is not None and linked_status == ContentStatus.published:
        if not force:
            title = getattr(linked, "title", None) or getattr(
                linked, "person_name", None
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"File is linked to published {row.linked_type}: "
                       f"'{title}'. Pass ?force=true to delete it and "
                       f"clear the link.",
            )
        if _editor.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an admin can delete a file linked to published content",
            )
    if linked is not None:
        _clear_linked_path(db, row, linked)
    # Delete the stored object (local disk or R2); delete is idempotent.
    get_storage().delete(_storage_key(row))
    filename = row.filename
    db.delete(row)
    db.commit()
    log_activity(db, _editor, "delete", "uploaded_files", file_id,
                 f"{filename} (section={row.section}, force={force})")
    return {"detail": "File deleted", "id": file_id}


@router.post("/admin/files/{file_id}/replace", response_model=UploadedFileOut)
def replace_file(
    file_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _editor: User = Editor,
):
    row = get_or_404(db, UploadedFile, file_id)
    try:
        _upload_type, _ext, max_bytes = validate_file_for_section(row.section, file)
    except HTTPException as exc:
        raise exc
    tmp_path, sha256, size = stage_upload(file, max_bytes)
    duplicate = (
        db.query(UploadedFile)
        .filter(UploadedFile.sha256 == sha256,
                UploadedFile.section == row.section,
                UploadedFile.id != row.id)
        .first()
    )
    if duplicate is not None:
        tmp_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Same content already stored as file {duplicate.id}",
        )
    old_stored = _resolve_stored_rel(row)
    old_dir = str(Path(row.original_path).parent)
    new_rel = safe_rel_path(
        f"{old_dir}/{file.filename}" if old_dir != "." else file.filename,
        file.filename or "upload",
    )
    # Probe duration from the staged temp file BEFORE it is finalised
    # (the final location may be R2, not local disk).
    duration = None
    if row.linked_type in ("audio", "video"):
        duration = probe_duration(tmp_path)
    stored_rel, rel_path = finalize_upload(
        row.section, new_rel, tmp_path, file.content_type
    )
    # Remove the old object once the new one is stored (only when the
    # key actually changed — same-key replace overwrites in place).
    if stored_rel != old_stored:
        get_storage().delete(logical_to_key(old_stored))
    row.filename = Path(rel_path).name
    row.original_path = rel_path
    row.mime = file.content_type
    row.size_bytes = size
    row.sha256 = sha256
    linked = _linked_row(db, row.linked_type, row.linked_id)
    if linked is not None:
        _model, field = LINKED_MODELS.get(row.linked_type or "", (None, None))
        if field:
            setattr(linked, field, stored_rel)
        if row.linked_type == "book":
            for volume in (
                db.query(BookVolume)
                .filter(BookVolume.book_id == linked.id)
                .all()
            ):
                if volume.file_path == old_stored:
                    volume.file_path = stored_rel
        if row.linked_type in ("audio", "video"):
            if duration is not None:
                linked.duration_seconds = duration
    db.commit()
    db.refresh(row)
    log_activity(db, _editor, "replace", "uploaded_files", row.id,
                 f"{row.filename} (section={row.section})")
    return _enrich(db, row)
