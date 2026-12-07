"""Admin endpoints (JWT + editor role) — CRUD for every section, stats,
testimonial moderation, book volumes, biography attachments, user
management, biography reorder."""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..activity import log_activity
from ..auth import hash_password
from ..database import get_db
from ..deps import pagination, require_admin, require_editor
from ..models import (
    AdminActivity,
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
    AdminActivityOut,
    ArticleCreate,
    ArticleOut,
    ArticleUpdate,
    AudioCreate,
    AudioOut,
    AudioUpdate,
    BiographyAttachmentCreate,
    BiographyAttachmentOut,
    BiographyAttachmentUpdate,
    BiographyChapterCreate,
    BiographyChapterOut,
    BiographyChapterUpdate,
    BookCreate,
    BookOut,
    BookUpdate,
    BookVolumeCreate,
    BookVolumeOut,
    BookVolumeUpdate,
    ReorderRequest,
    TestimonialCreate,
    TestimonialOut,
    TestimonialUpdate,
    UserCreate,
    UserOut,
    UserUpdate,
    VideoCreate,
    VideoOut,
    VideoUpdate,
)
from ..uploads import disk_path_for_stored, probe_duration
from .crud import (
    apply_search,
    create_item,
    delete_item,
    get_or_404,
    list_page,
    update_item,
)

router = APIRouter(prefix="/api/v1", tags=["admin"])
Admin = Depends(require_admin)
Editor = Depends(require_editor)


def _fill_duration(db, model, item_id: int, force: bool = False):
    """Fill duration_seconds from the stored audio/video file via ffprobe
    when it is missing (or when force=True and the file was just changed).
    Fail soft: leaves the value null when probing fails. On the R2 backend
    the object is fetched to a temp file first (deleted afterwards)."""
    row = db.get(model, item_id)
    if row is None or not row.file_path:
        return
    if row.duration_seconds is not None and not force:
        return
    duration = None
    path = disk_path_for_stored(row.file_path)
    if path is not None and path.is_file():
        duration = probe_duration(path)
    else:
        try:
            from ..storage import get_storage, logical_to_key

            tmp = get_storage().fetch_to_temp(logical_to_key(row.file_path))
            try:
                duration = probe_duration(tmp)
            finally:
                tmp.unlink(missing_ok=True)
        except Exception:  # noqa: BLE001 - fail soft by design
            return
    if duration is not None:
        row.duration_seconds = duration
        db.commit()
        db.refresh(row)


def _admin_list(db, model, out, page, per_page, q=None, fields=None, status=None):
    query = db.query(model).order_by(model.created_at.desc(), model.id.desc())
    if status:
        query = query.filter(model.status == status)
    if q:
        query = apply_search(query, model, q, fields or ["title", "description"])
    return list_page(query, page, per_page, out)


def _status_param(status: ContentStatus | None = Query(None)):
    return status


# ------------------------------------------------------------------- stats
@router.get("/admin/stats")
def admin_stats(db: Session = Depends(get_db), _admin: User = Editor):
    def counts(model, extra=None):
        base = db.query(model)
        if extra is not None:
            base = base.filter(extra)
        total = base.count()
        published = base.filter(model.status == ContentStatus.published).count()
        draft = base.filter(model.status == ContentStatus.draft).count()
        review = base.filter(model.status == ContentStatus.review).count()
        archived = base.filter(model.status == ContentStatus.archived).count()
        return {
            "total": total,
            "published": published,
            "draft": draft,
            "review": review,
            "archived": archived,
        }

    return {
        "audio": counts(AudioItem),
        "videos": counts(VideoItem),
        "books": counts(Book),
        "articles": counts(Article),
        "testimonials": counts(Testimonial),
        "testimonials_pending": db.query(Testimonial)
        .filter(Testimonial.approved.is_(False))
        .count(),
        "biography_chapters": counts(BiographyChapter),
        "biography_attachments": counts(BiographyAttachment),
        "uploaded_files": counts(UploadedFile),
        "users": db.query(func.count(User.id)).scalar(),
        # Object-storage usage vs the R2 free allowance (10 GB).
        # warning at >=80%, full at 100% (uploads are then rejected 413).
        "storage": _storage_stats(),
    }


def _storage_stats() -> dict:
    """Storage usage summary for the dashboard. Never breaks stats:
    on any error the dashboard gets used_bytes=None plus the error."""
    from ..config import settings as _settings
    from ..storage import storage_usage_summary

    try:
        return storage_usage_summary()
    except Exception as exc:  # noqa: BLE001 - stats must never fail
        return {
            "backend": _settings.STORAGE_BACKEND,
            "used_bytes": None,
            "limit_bytes": None,
            "used_percent": None,
            "warning": False,
            "full": False,
            "error": str(exc)[:200],
        }


# ------------------------------------------------------- backup / manifest
@router.get("/admin/backup/manifest")
def admin_storage_manifest(
    db: Session = Depends(get_db), _admin: User = Admin,
):
    """Storage manifest for backups (admin only): every stored object
    (key, size, etag, SHA-256 where the database knows it) plus every
    database file row and any DB rows missing from storage. On Render
    (no shell access) this is how the owner downloads the manifest:
    the DB dump (pg_dump, see DEPLOYMENT.md) holds all metadata, and
    this manifest proves which objects exist in R2."""
    from ..backup import build_storage_manifest

    return build_storage_manifest(db)


# ------------------------------------------------------------------- audio
@router.get("/admin/audio")
def admin_list_audio(
    db: Session = Depends(get_db), _admin: User = Editor,
    page_per: tuple[int, int] = Depends(pagination),
    q: str | None = Query(None),
    status: ContentStatus | None = Query(None),
):
    page, per_page = page_per
    return _admin_list(db, AudioItem, AudioOut, page, per_page, q,
                       ["title", "description", "topic"], status)


@router.get("/admin/audio/{item_id}", response_model=AudioOut)
def admin_get_audio(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    return AudioOut.model_validate(get_or_404(db, AudioItem, item_id), from_attributes=True)


@router.post("/admin/audio", response_model=AudioOut, status_code=201)
def admin_create_audio(payload: AudioCreate, db: Session = Depends(get_db), _admin: User = Editor):
    out = create_item(db, AudioItem, payload.model_dump(), AudioOut, actor=_admin)
    _fill_duration(db, AudioItem, out.id)
    return AudioOut.model_validate(db.get(AudioItem, out.id), from_attributes=True)


@router.put("/admin/audio/{item_id}", response_model=AudioOut)
def admin_update_audio(item_id: int, payload: AudioUpdate, db: Session = Depends(get_db), _admin: User = Editor):
    data = payload.model_dump(exclude_unset=True)
    out = update_item(db, AudioItem, item_id, data, AudioOut, actor=_admin)
    if "file_path" in data and "duration_seconds" not in data:
        _fill_duration(db, AudioItem, item_id, force=True)
        out = AudioOut.model_validate(db.get(AudioItem, item_id), from_attributes=True)
    return out


@router.delete("/admin/audio/{item_id}", status_code=204)
def admin_delete_audio(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    delete_item(db, AudioItem, item_id, actor=_admin)


# ------------------------------------------------------------------ videos
@router.get("/admin/videos")
def admin_list_videos(
    db: Session = Depends(get_db), _admin: User = Editor,
    page_per: tuple[int, int] = Depends(pagination),
    q: str | None = Query(None),
    status: ContentStatus | None = Query(None),
):
    page, per_page = page_per
    return _admin_list(db, VideoItem, VideoOut, page, per_page, q,
                       ["title", "description"], status)


@router.get("/admin/videos/{item_id}", response_model=VideoOut)
def admin_get_video(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    return VideoOut.model_validate(get_or_404(db, VideoItem, item_id), from_attributes=True)


@router.post("/admin/videos", response_model=VideoOut, status_code=201)
def admin_create_video(payload: VideoCreate, db: Session = Depends(get_db), _admin: User = Editor):
    out = create_item(db, VideoItem, payload.model_dump(), VideoOut, actor=_admin)
    _fill_duration(db, VideoItem, out.id)
    return VideoOut.model_validate(db.get(VideoItem, out.id), from_attributes=True)


@router.put("/admin/videos/{item_id}", response_model=VideoOut)
def admin_update_video(item_id: int, payload: VideoUpdate, db: Session = Depends(get_db), _admin: User = Editor):
    data = payload.model_dump(exclude_unset=True)
    out = update_item(db, VideoItem, item_id, data, VideoOut, actor=_admin)
    if "file_path" in data and "duration_seconds" not in data:
        _fill_duration(db, VideoItem, item_id, force=True)
        out = VideoOut.model_validate(db.get(VideoItem, item_id), from_attributes=True)
    return out


@router.delete("/admin/videos/{item_id}", status_code=204)
def admin_delete_video(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    delete_item(db, VideoItem, item_id, actor=_admin)


# ------------------------------------------------------------------- books
@router.get("/admin/books")
def admin_list_books(
    db: Session = Depends(get_db), _admin: User = Editor,
    page_per: tuple[int, int] = Depends(pagination),
    q: str | None = Query(None),
    status: ContentStatus | None = Query(None),
):
    page, per_page = page_per
    return _admin_list(db, Book, BookOut, page, per_page, q,
                       ["title", "description", "author", "intro"], status)


@router.get("/admin/books/{item_id}", response_model=BookOut)
def admin_get_book(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    return BookOut.model_validate(get_or_404(db, Book, item_id), from_attributes=True)


@router.post("/admin/books", response_model=BookOut, status_code=201)
def admin_create_book(payload: BookCreate, db: Session = Depends(get_db), _admin: User = Editor):
    return create_item(db, Book, payload.model_dump(), BookOut, actor=_admin)


@router.put("/admin/books/{item_id}", response_model=BookOut)
def admin_update_book(item_id: int, payload: BookUpdate, db: Session = Depends(get_db), _admin: User = Editor):
    return update_item(db, Book, item_id, payload.model_dump(exclude_unset=True), BookOut, actor=_admin)


@router.delete("/admin/books/{item_id}", status_code=204)
def admin_delete_book(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    delete_item(db, Book, item_id, actor=_admin)


@router.get("/admin/books/{book_id}/volumes")
def admin_list_volumes(
    book_id: int, db: Session = Depends(get_db), _admin: User = Editor,
    page_per: tuple[int, int] = Depends(pagination),
):
    get_or_404(db, Book, book_id)
    page, per_page = page_per
    query = db.query(BookVolume).filter(BookVolume.book_id == book_id).order_by(BookVolume.volume_no)
    return list_page(query, page, per_page, BookVolumeOut)


@router.post("/admin/books/{book_id}/volumes", response_model=BookVolumeOut, status_code=201)
def admin_create_volume(book_id: int, payload: BookVolumeCreate, db: Session = Depends(get_db), _admin: User = Editor):
    get_or_404(db, Book, book_id)
    data = payload.model_dump()
    data["book_id"] = book_id
    return create_item(db, BookVolume, data, BookVolumeOut, actor=_admin)


@router.put("/admin/volumes/{volume_id}", response_model=BookVolumeOut)
def admin_update_volume(volume_id: int, payload: BookVolumeUpdate, db: Session = Depends(get_db), _admin: User = Editor):
    return update_item(db, BookVolume, volume_id, payload.model_dump(exclude_unset=True), BookVolumeOut, actor=_admin)


@router.delete("/admin/volumes/{volume_id}", status_code=204)
def admin_delete_volume(volume_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    delete_item(db, BookVolume, volume_id, actor=_admin)


# ---------------------------------------------------------------- articles
@router.get("/admin/articles")
def admin_list_articles(
    db: Session = Depends(get_db), _admin: User = Editor,
    page_per: tuple[int, int] = Depends(pagination),
    q: str | None = Query(None),
    category: str | None = Query(None),
    source: str | None = Query(None),
    status: ContentStatus | None = Query(None),
):
    page, per_page = page_per
    query = db.query(Article).order_by(Article.created_at.desc(), Article.id.desc())
    if status:
        query = query.filter(Article.status == status)
    if q:
        query = apply_search(query, Article, q, ["title", "description", "body", "category", "source"])
    if category:
        query = query.filter(Article.category == category)
    if source:
        query = query.filter(Article.source == source)
    return list_page(query, page, per_page, ArticleOut)


@router.get("/admin/articles/{item_id}", response_model=ArticleOut)
def admin_get_article(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    return ArticleOut.model_validate(get_or_404(db, Article, item_id), from_attributes=True)


@router.post("/admin/articles", response_model=ArticleOut, status_code=201)
def admin_create_article(payload: ArticleCreate, db: Session = Depends(get_db), _admin: User = Editor):
    return create_item(db, Article, payload.model_dump(), ArticleOut, actor=_admin)


@router.put("/admin/articles/{item_id}", response_model=ArticleOut)
def admin_update_article(item_id: int, payload: ArticleUpdate, db: Session = Depends(get_db), _admin: User = Editor):
    return update_item(db, Article, item_id, payload.model_dump(exclude_unset=True), ArticleOut, actor=_admin)


@router.delete("/admin/articles/{item_id}", status_code=204)
def admin_delete_article(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    delete_item(db, Article, item_id, actor=_admin)


# ------------------------------------------------------------ testimonials
@router.get("/admin/testimonials")
def admin_list_testimonials(
    db: Session = Depends(get_db), _admin: User = Editor,
    page_per: tuple[int, int] = Depends(pagination),
    q: str | None = Query(None),
    status: ContentStatus | None = Query(None),
):
    page, per_page = page_per
    return _admin_list(db, Testimonial, TestimonialOut, page, per_page, q,
                       ["person_name", "designation", "text"], status)


@router.get("/admin/testimonials/{item_id}", response_model=TestimonialOut)
def admin_get_testimonial(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    return TestimonialOut.model_validate(get_or_404(db, Testimonial, item_id), from_attributes=True)


@router.post("/admin/testimonials", response_model=TestimonialOut, status_code=201)
def admin_create_testimonial(payload: TestimonialCreate, db: Session = Depends(get_db), _admin: User = Editor):
    return create_item(db, Testimonial, payload.model_dump(), TestimonialOut, actor=_admin)


@router.put("/admin/testimonials/{item_id}", response_model=TestimonialOut)
def admin_update_testimonial(item_id: int, payload: TestimonialUpdate, db: Session = Depends(get_db), _admin: User = Editor):
    return update_item(db, Testimonial, item_id, payload.model_dump(exclude_unset=True), TestimonialOut, actor=_admin)


@router.delete("/admin/testimonials/{item_id}", status_code=204)
def admin_delete_testimonial(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    delete_item(db, Testimonial, item_id, actor=_admin)


@router.post("/admin/testimonials/{item_id}/approve", response_model=TestimonialOut)
def admin_approve_testimonial(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    row = get_or_404(db, Testimonial, item_id)
    row.approved = True
    row.status = ContentStatus.published
    db.commit()
    db.refresh(row)
    log_activity(db, _admin, "approve", "testimonials", item_id, row.person_name)
    return TestimonialOut.model_validate(row, from_attributes=True)


@router.post("/admin/testimonials/{item_id}/reject", response_model=TestimonialOut)
def admin_reject_testimonial(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    row = get_or_404(db, Testimonial, item_id)
    row.approved = False
    row.status = ContentStatus.archived
    db.commit()
    db.refresh(row)
    log_activity(db, _admin, "reject", "testimonials", item_id, row.person_name)
    return TestimonialOut.model_validate(row, from_attributes=True)


# --------------------------------------------------------------- biography
@router.get("/admin/biography")
def admin_list_biography(
    db: Session = Depends(get_db), _admin: User = Editor,
    page_per: tuple[int, int] = Depends(pagination),
    q: str | None = Query(None),
    status: ContentStatus | None = Query(None),
):
    page, per_page = page_per
    query = db.query(BiographyChapter).order_by(
        BiographyChapter.sort_order, BiographyChapter.chapter_no
    )
    if status:
        query = query.filter(BiographyChapter.status == status)
    if q:
        query = apply_search(query, BiographyChapter, q, ["title", "body"])
    return list_page(query, page, per_page, BiographyChapterOut)


@router.get("/admin/biography/{item_id}", response_model=BiographyChapterOut)
def admin_get_biography(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    return BiographyChapterOut.model_validate(get_or_404(db, BiographyChapter, item_id), from_attributes=True)


@router.post("/admin/biography", response_model=BiographyChapterOut, status_code=201)
def admin_create_biography(payload: BiographyChapterCreate, db: Session = Depends(get_db), _admin: User = Editor):
    return create_item(db, BiographyChapter, payload.model_dump(), BiographyChapterOut, actor=_admin)


@router.put("/admin/biography/{item_id}", response_model=BiographyChapterOut)
def admin_update_biography(item_id: int, payload: BiographyChapterUpdate, db: Session = Depends(get_db), _admin: User = Editor):
    return update_item(db, BiographyChapter, item_id, payload.model_dump(exclude_unset=True), BiographyChapterOut, actor=_admin)


@router.delete("/admin/biography/{item_id}", status_code=204)
def admin_delete_biography(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    delete_item(db, BiographyChapter, item_id, actor=_admin)


@router.get("/admin/biography-attachments")
def admin_list_attachments(
    db: Session = Depends(get_db), _admin: User = Editor,
    page_per: tuple[int, int] = Depends(pagination),
    q: str | None = Query(None),
    status: ContentStatus | None = Query(None),
):
    page, per_page = page_per
    return _admin_list(db, BiographyAttachment, BiographyAttachmentOut, page, per_page, q,
                       ["title", "description"], status)


@router.get("/admin/biography-attachments/{item_id}", response_model=BiographyAttachmentOut)
def admin_get_attachment(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    return BiographyAttachmentOut.model_validate(get_or_404(db, BiographyAttachment, item_id), from_attributes=True)


@router.post("/admin/biography-attachments", response_model=BiographyAttachmentOut, status_code=201)
def admin_create_attachment(payload: BiographyAttachmentCreate, db: Session = Depends(get_db), _admin: User = Editor):
    return create_item(db, BiographyAttachment, payload.model_dump(), BiographyAttachmentOut, actor=_admin)


@router.put("/admin/biography-attachments/{item_id}", response_model=BiographyAttachmentOut)
def admin_update_attachment(item_id: int, payload: BiographyAttachmentUpdate, db: Session = Depends(get_db), _admin: User = Editor):
    return update_item(db, BiographyAttachment, item_id, payload.model_dump(exclude_unset=True), BiographyAttachmentOut, actor=_admin)


@router.delete("/admin/biography-attachments/{item_id}", status_code=204)
def admin_delete_attachment(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    delete_item(db, BiographyAttachment, item_id, actor=_admin)


# ------------------------------------------------- admin write on sections
# The task contract also exposes POST/PUT/DELETE directly on /api/v1/<section>
# (admin-only). These aliases keep the public GETs and admin writes on the
# same resource path; /api/v1/admin/<section> above is the canonical admin
# surface with status filters and single-record GETs.
@router.post("/audio", response_model=AudioOut, status_code=201)
def write_create_audio(payload: AudioCreate, db: Session = Depends(get_db), _admin: User = Editor):
    out = create_item(db, AudioItem, payload.model_dump(), AudioOut, actor=_admin)
    _fill_duration(db, AudioItem, out.id)
    return AudioOut.model_validate(db.get(AudioItem, out.id), from_attributes=True)


@router.put("/audio/{item_id}", response_model=AudioOut)
def write_update_audio(item_id: int, payload: AudioUpdate, db: Session = Depends(get_db), _admin: User = Editor):
    data = payload.model_dump(exclude_unset=True)
    out = update_item(db, AudioItem, item_id, data, AudioOut, actor=_admin)
    if "file_path" in data and "duration_seconds" not in data:
        _fill_duration(db, AudioItem, item_id, force=True)
        out = AudioOut.model_validate(db.get(AudioItem, item_id), from_attributes=True)
    return out


@router.delete("/audio/{item_id}", status_code=204)
def write_delete_audio(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    delete_item(db, AudioItem, item_id, actor=_admin)


@router.post("/videos", response_model=VideoOut, status_code=201)
def write_create_video(payload: VideoCreate, db: Session = Depends(get_db), _admin: User = Editor):
    out = create_item(db, VideoItem, payload.model_dump(), VideoOut, actor=_admin)
    _fill_duration(db, VideoItem, out.id)
    return VideoOut.model_validate(db.get(VideoItem, out.id), from_attributes=True)


@router.put("/videos/{item_id}", response_model=VideoOut)
def write_update_video(item_id: int, payload: VideoUpdate, db: Session = Depends(get_db), _admin: User = Editor):
    data = payload.model_dump(exclude_unset=True)
    out = update_item(db, VideoItem, item_id, data, VideoOut, actor=_admin)
    if "file_path" in data and "duration_seconds" not in data:
        _fill_duration(db, VideoItem, item_id, force=True)
        out = VideoOut.model_validate(db.get(VideoItem, item_id), from_attributes=True)
    return out


@router.delete("/videos/{item_id}", status_code=204)
def write_delete_video(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    delete_item(db, VideoItem, item_id, actor=_admin)


@router.post("/books", response_model=BookOut, status_code=201)
def write_create_book(payload: BookCreate, db: Session = Depends(get_db), _admin: User = Editor):
    return create_item(db, Book, payload.model_dump(), BookOut, actor=_admin)


@router.put("/books/{item_id}", response_model=BookOut)
def write_update_book(item_id: int, payload: BookUpdate, db: Session = Depends(get_db), _admin: User = Editor):
    return update_item(db, Book, item_id, payload.model_dump(exclude_unset=True), BookOut, actor=_admin)


@router.delete("/books/{item_id}", status_code=204)
def write_delete_book(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    delete_item(db, Book, item_id, actor=_admin)


@router.post("/articles", response_model=ArticleOut, status_code=201)
def write_create_article(payload: ArticleCreate, db: Session = Depends(get_db), _admin: User = Editor):
    return create_item(db, Article, payload.model_dump(), ArticleOut, actor=_admin)


@router.put("/articles/{item_id}", response_model=ArticleOut)
def write_update_article(item_id: int, payload: ArticleUpdate, db: Session = Depends(get_db), _admin: User = Editor):
    return update_item(db, Article, item_id, payload.model_dump(exclude_unset=True), ArticleOut, actor=_admin)


@router.delete("/articles/{item_id}", status_code=204)
def write_delete_article(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    delete_item(db, Article, item_id, actor=_admin)


@router.post("/testimonials", response_model=TestimonialOut, status_code=201)
def write_create_testimonial(payload: TestimonialCreate, db: Session = Depends(get_db), _admin: User = Editor):
    return create_item(db, Testimonial, payload.model_dump(), TestimonialOut, actor=_admin)


@router.put("/testimonials/{item_id}", response_model=TestimonialOut)
def write_update_testimonial(item_id: int, payload: TestimonialUpdate, db: Session = Depends(get_db), _admin: User = Editor):
    return update_item(db, Testimonial, item_id, payload.model_dump(exclude_unset=True), TestimonialOut, actor=_admin)


@router.delete("/testimonials/{item_id}", status_code=204)
def write_delete_testimonial(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    delete_item(db, Testimonial, item_id, actor=_admin)


@router.post("/testimonials/{item_id}/approve", response_model=TestimonialOut)
def write_approve_testimonial(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    row = get_or_404(db, Testimonial, item_id)
    row.approved = True
    row.status = ContentStatus.published
    db.commit()
    db.refresh(row)
    log_activity(db, _admin, "approve", "testimonials", item_id, row.person_name)
    return TestimonialOut.model_validate(row, from_attributes=True)


@router.post("/testimonials/{item_id}/reject", response_model=TestimonialOut)
def write_reject_testimonial(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    row = get_or_404(db, Testimonial, item_id)
    row.approved = False
    row.status = ContentStatus.archived
    db.commit()
    db.refresh(row)
    log_activity(db, _admin, "reject", "testimonials", item_id, row.person_name)
    return TestimonialOut.model_validate(row, from_attributes=True)


@router.post("/biography", response_model=BiographyChapterOut, status_code=201)
def write_create_biography(payload: BiographyChapterCreate, db: Session = Depends(get_db), _admin: User = Editor):
    return create_item(db, BiographyChapter, payload.model_dump(), BiographyChapterOut, actor=_admin)


@router.put("/biography/{item_id}", response_model=BiographyChapterOut)
def write_update_biography(item_id: int, payload: BiographyChapterUpdate, db: Session = Depends(get_db), _admin: User = Editor):
    return update_item(db, BiographyChapter, item_id, payload.model_dump(exclude_unset=True), BiographyChapterOut, actor=_admin)


@router.delete("/biography/{item_id}", status_code=204)
def write_delete_biography(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    delete_item(db, BiographyChapter, item_id, actor=_admin)


@router.post("/biography/attachments", response_model=BiographyAttachmentOut, status_code=201)
def write_create_attachment(payload: BiographyAttachmentCreate, db: Session = Depends(get_db), _admin: User = Editor):
    return create_item(db, BiographyAttachment, payload.model_dump(), BiographyAttachmentOut, actor=_admin)


@router.put("/biography/attachments/{item_id}", response_model=BiographyAttachmentOut)
def write_update_attachment(item_id: int, payload: BiographyAttachmentUpdate, db: Session = Depends(get_db), _admin: User = Editor):
    return update_item(db, BiographyAttachment, item_id, payload.model_dump(exclude_unset=True), BiographyAttachmentOut, actor=_admin)


@router.delete("/biography/attachments/{item_id}", status_code=204)
def write_delete_attachment(item_id: int, db: Session = Depends(get_db), _admin: User = Editor):
    delete_item(db, BiographyAttachment, item_id, actor=_admin)


# ------------------------------------------------------------- activity log
@router.get("/admin/activity")
def admin_list_activity(
    db: Session = Depends(get_db), _editor: User = Editor,
    page_per: tuple[int, int] = Depends(pagination),
):
    """Audit log, newest first."""
    page, per_page = page_per
    query = db.query(AdminActivity).order_by(
        AdminActivity.created_at.desc(), AdminActivity.id.desc()
    )
    return list_page(query, page, per_page, AdminActivityOut)


# ---------------------------------------------------------- user management
# Admin only. Roles assignable through the API are "admin" and "editor"
# (validated here; the DB CHECK also permits legacy "user" rows).
ALLOWED_ROLES = ("admin", "editor")


@router.get("/admin/users", response_model=list[UserOut])
def admin_list_users(
    db: Session = Depends(get_db), _admin: User = Depends(require_admin)
):
    rows = db.query(User).order_by(User.username).all()
    return [UserOut.model_validate(r, from_attributes=True) for r in rows]


@router.post("/admin/users", response_model=UserOut, status_code=201)
def admin_create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    if payload.role not in ALLOWED_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Role must be one of: {', '.join(ALLOWED_ROLES)}",
        )
    if db.query(User).filter(User.username == payload.username).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already exists",
        )
    row = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    log_activity(db, _admin, "create", "users", row.id,
                 f"{row.username} ({row.role})")
    return UserOut.model_validate(row, from_attributes=True)


@router.put("/admin/users/{user_id}", response_model=UserOut)
def admin_update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    row = get_or_404(db, User, user_id)
    if payload.role is not None:
        if payload.role not in ALLOWED_ROLES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Role must be one of: {', '.join(ALLOWED_ROLES)}",
            )
        row.role = payload.role
    if payload.password is not None:
        # Never log the password itself.
        row.password_hash = hash_password(payload.password)
    db.commit()
    db.refresh(row)
    log_activity(db, _admin, "update", "users", row.id,
                 f"{row.username} ({row.role})")
    return UserOut.model_validate(row, from_attributes=True)


@router.delete("/admin/users/{user_id}", status_code=204)
def admin_delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    row = get_or_404(db, User, user_id)
    if row.id == _admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your own account",
        )
    if row.role == "admin":
        admin_count = (
            db.query(func.count(User.id)).filter(User.role == "admin").scalar()
        )
        if admin_count <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot delete the last admin",
            )
    username = row.username
    db.delete(row)
    db.commit()
    log_activity(db, _admin, "delete", "users", user_id, username)


# ---------------------------------------------------------- biography reorder
@router.post("/admin/biography/reorder")
def admin_reorder_biography(
    payload: ReorderRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_editor),
):
    """Set chapter sort_order 0..n in the given chapter-id order."""
    rows = {
        c.id: c
        for c in db.query(BiographyChapter)
        .filter(BiographyChapter.id.in_(payload.chapter_ids))
        .all()
    }
    missing = [cid for cid in payload.chapter_ids if cid not in rows]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chapter(s) not found: {missing}",
        )
    for order, cid in enumerate(payload.chapter_ids):
        rows[cid].sort_order = order
    db.commit()
    log_activity(db, _admin, "reorder", "biography_chapters", None,
                 f"{len(payload.chapter_ids)} chapters reordered")
    return {"updated": len(payload.chapter_ids),
            "chapter_ids": payload.chapter_ids}
