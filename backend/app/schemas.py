"""Pydantic schemas for request/response bodies (see API.md)."""
from datetime import date, datetime

from pydantic import BaseModel, Field

from .models import ContentStatus


# ------------------------------------------------------------------ auth
class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: int
    username: str
    role: str
    created_at: datetime | None = None


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8)


class AdminResetPasswordRequest(BaseModel):
    username: str
    new_password: str = Field(min_length=8)


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=100)
    password: str = Field(min_length=8)
    # Only admin/editor may be created through the API; role "user" is not
    # assignable here (the DB CHECK also permits "user" for legacy rows).
    role: str = "editor"


class UserUpdate(BaseModel):
    role: str | None = None
    password: str | None = Field(default=None, min_length=8)


# ------------------------------------------------------- admin panel (v1.1)
class UploadedFileOut(BaseModel):
    id: int
    filename: str
    original_path: str
    section: str
    mime: str | None = None
    size_bytes: int | None = None
    sha256: str
    status: ContentStatus
    linked_type: str | None = None
    linked_id: int | None = None
    uploaded_by: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    # Enriched by the file-manager endpoints (not stored).
    linked_title: str | None = None
    linked_status: str | None = None
    unused: bool = True
    # Resolved logical path ('uploads/<dir>/<file>') — enriched, not
    # stored. The admin UI uses it for preview/download.
    file_path: str | None = None


class AdminActivityOut(BaseModel):
    id: int
    user_id: int | None = None
    username: str | None = None
    action: str
    entity_type: str | None = None
    entity_id: int | None = None
    detail: str | None = None
    created_at: datetime | None = None


class BulkFileResult(BaseModel):
    filename: str
    original_path: str
    status: str  # stored | duplicate | error
    file_id: int | None = None
    content_id: int | None = None
    content_type: str | None = None
    sha256: str | None = None
    size: int | None = None
    message: str | None = None


class BulkUploadResponse(BaseModel):
    section: str
    results: list[BulkFileResult]
    stored: int
    duplicates: int
    errors: int


class ReorderRequest(BaseModel):
    chapter_ids: list[int] = Field(min_length=1)


# -------------------------------------------------------------- pagination
class PageOut(BaseModel):
    items: list
    total: int
    page: int
    per_page: int
    pages: int


def page_envelope(items: list, total: int, page: int, per_page: int) -> dict:
    pages = (total + per_page - 1) // per_page if total else 0
    return {
        "items": items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": pages,
    }


# -------------------------------------------------------------- shared
class StatusMixin(BaseModel):
    status: ContentStatus = ContentStatus.draft


class AudioBase(BaseModel):
    title: str
    description: str | None = None
    topic: str | None = None
    duration_seconds: int | None = None
    file_path: str | None = None
    file_size: int | None = None
    mime: str | None = None
    published_date: date | None = None


class AudioCreate(AudioBase, StatusMixin):
    pass


class AudioUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    topic: str | None = None
    duration_seconds: int | None = None
    file_path: str | None = None
    file_size: int | None = None
    mime: str | None = None
    published_date: date | None = None
    status: ContentStatus | None = None


class AudioOut(AudioBase):
    id: int
    status: ContentStatus
    created_at: datetime | None = None
    updated_at: datetime | None = None


class VideoBase(BaseModel):
    title: str
    description: str | None = None
    duration_seconds: int | None = None
    file_path: str | None = None
    stream_url: str | None = None
    thumbnail_path: str | None = None
    file_size: int | None = None
    mime: str | None = None
    published_date: date | None = None


class VideoCreate(VideoBase, StatusMixin):
    pass


class VideoUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    duration_seconds: int | None = None
    file_path: str | None = None
    stream_url: str | None = None
    thumbnail_path: str | None = None
    file_size: int | None = None
    mime: str | None = None
    published_date: date | None = None
    status: ContentStatus | None = None


class VideoOut(VideoBase):
    id: int
    status: ContentStatus
    created_at: datetime | None = None
    updated_at: datetime | None = None


class BookVolumeBase(BaseModel):
    volume_no: int
    title: str
    file_path: str | None = None
    pages: int | None = None
    file_size: int | None = None
    mime: str | None = None


class BookVolumeCreate(BookVolumeBase):
    pass


class BookVolumeUpdate(BaseModel):
    volume_no: int | None = None
    title: str | None = None
    file_path: str | None = None
    pages: int | None = None
    file_size: int | None = None
    mime: str | None = None


class BookVolumeOut(BookVolumeBase):
    id: int
    book_id: int
    created_at: datetime | None = None
    updated_at: datetime | None = None


class BookBase(BaseModel):
    title: str
    description: str | None = None
    author: str | None = None
    intro: str | None = None
    cover_path: str | None = None
    published_info: str | None = None


class BookCreate(BookBase, StatusMixin):
    pass


class BookUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    author: str | None = None
    intro: str | None = None
    cover_path: str | None = None
    published_info: str | None = None
    status: ContentStatus | None = None


class BookOut(BookBase):
    id: int
    status: ContentStatus
    volumes: list[BookVolumeOut] = []
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ArticleBase(BaseModel):
    title: str
    description: str | None = None
    body: str | None = None
    source: str | None = None
    issue_no: str | None = None
    page_no: str | None = None
    category: str | None = None
    pdf_path: str | None = None
    allow_download: bool = True


class ArticleCreate(ArticleBase, StatusMixin):
    pass


class ArticleUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    body: str | None = None
    source: str | None = None
    issue_no: str | None = None
    page_no: str | None = None
    category: str | None = None
    pdf_path: str | None = None
    allow_download: bool | None = None
    status: ContentStatus | None = None


class ArticleOut(ArticleBase):
    id: int
    status: ContentStatus
    created_at: datetime | None = None
    updated_at: datetime | None = None


class TestimonialBase(BaseModel):
    person_name: str
    designation: str | None = None
    photo_path: str | None = None
    text: str
    title: str | None = None
    description: str | None = None


class TestimonialCreate(TestimonialBase, StatusMixin):
    approved: bool = False


class TestimonialUpdate(BaseModel):
    person_name: str | None = None
    designation: str | None = None
    photo_path: str | None = None
    text: str | None = None
    title: str | None = None
    description: str | None = None
    approved: bool | None = None
    status: ContentStatus | None = None


class TestimonialOut(TestimonialBase):
    id: int
    approved: bool
    status: ContentStatus
    created_at: datetime | None = None
    updated_at: datetime | None = None


class TestimonialSubmitRequest(BaseModel):
    """Public testimonial submission (POST /api/v1/testimonials/submit).

    Field names match the public form on pages/tassurat.html, which posts
    {name, designation, text}. Stored as an unapproved draft; an admin
    approves it before it becomes publicly visible.
    """

    name: str = Field(min_length=1, max_length=200)
    designation: str | None = Field(default=None, max_length=200)
    text: str = Field(min_length=10, max_length=2000)


class TestimonialSubmitResponse(BaseModel):
    id: int
    message: str


class BiographyChapterBase(BaseModel):
    chapter_no: int
    title: str
    body: str | None = None
    photo_path: str | None = None
    sort_order: int = 0
    description: str | None = None


class BiographyChapterCreate(BiographyChapterBase, StatusMixin):
    pass


class BiographyChapterUpdate(BaseModel):
    chapter_no: int | None = None
    title: str | None = None
    body: str | None = None
    photo_path: str | None = None
    sort_order: int | None = None
    description: str | None = None
    status: ContentStatus | None = None


class BiographyChapterOut(BiographyChapterBase):
    id: int
    status: ContentStatus
    created_at: datetime | None = None
    updated_at: datetime | None = None


class BiographyAttachmentBase(BaseModel):
    title: str
    description: str | None = None
    file_path: str | None = None
    file_size: int | None = None
    mime: str | None = None


class BiographyAttachmentCreate(BiographyAttachmentBase, StatusMixin):
    pass


class BiographyAttachmentUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    file_path: str | None = None
    file_size: int | None = None
    mime: str | None = None
    status: ContentStatus | None = None


class BiographyAttachmentOut(BiographyAttachmentBase):
    id: int
    status: ContentStatus
    created_at: datetime | None = None
    updated_at: datetime | None = None


# ---------------------------------------------------------------- search
class SearchGroup(BaseModel):
    items: list
    total: int


class SearchResponse(BaseModel):
    audio: SearchGroup
    videos: SearchGroup
    books: SearchGroup
    articles: SearchGroup
    testimonials: SearchGroup
    biography: SearchGroup
