"""Public (unauthenticated) endpoints — published content only, always."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import pagination
from ..models import (
    Article,
    AudioItem,
    BiographyAttachment,
    BiographyChapter,
    Book,
    BookVolume,
    ContentStatus,
    Testimonial,
    VideoItem,
)
from ..schemas import (
    ArticleOut,
    AudioOut,
    BiographyAttachmentOut,
    BiographyChapterOut,
    BookOut,
    SearchResponse,
    TestimonialOut,
    TestimonialSubmitRequest,
    TestimonialSubmitResponse,
    VideoOut,
)
from .crud import apply_search, get_or_404, list_page, public_only

router = APIRouter(prefix="/api/v1", tags=["public"])

SEARCH_FIELDS = {
    "audio": (AudioItem, AudioOut, ["title", "description", "topic"]),
    "videos": (VideoItem, VideoOut, ["title", "description"]),
    "books": (Book, BookOut, ["title", "description", "author", "intro"]),
    "articles": (Article, ArticleOut, ["title", "description", "body", "category", "source"]),
    "testimonials": (Testimonial, TestimonialOut, ["person_name", "designation", "text"]),
    "biography": (BiographyChapter, BiographyChapterOut, ["title", "body"]),
}


def _public_list(db, model, out, page, per_page, q=None, fields=None):
    query = public_only(db.query(model), model).order_by(
        model.created_at.desc(), model.id.desc()
    )
    if q:
        query = apply_search(query, model, q, fields or ["title", "description"])
    return list_page(query, page, per_page, out)


# ------------------------------------------------------------------- audio
@router.get("/audio")
def list_audio(
    db: Session = Depends(get_db),
    page_per: tuple[int, int] = Depends(pagination),
    q: str | None = Query(None),
):
    page, per_page = page_per
    return _public_list(db, AudioItem, AudioOut, page, per_page, q,
                        ["title", "description", "topic"])


@router.get("/audio/{item_id}", response_model=AudioOut)
def get_audio(item_id: int, db: Session = Depends(get_db)):
    row = get_or_404(db, AudioItem, item_id)
    if row.status != ContentStatus.published:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return AudioOut.model_validate(row, from_attributes=True)


# ------------------------------------------------------------------ videos
@router.get("/videos")
def list_videos(
    db: Session = Depends(get_db),
    page_per: tuple[int, int] = Depends(pagination),
    q: str | None = Query(None),
):
    page, per_page = page_per
    return _public_list(db, VideoItem, VideoOut, page, per_page, q,
                        ["title", "description"])


@router.get("/videos/{item_id}", response_model=VideoOut)
def get_video(item_id: int, db: Session = Depends(get_db)):
    row = get_or_404(db, VideoItem, item_id)
    if row.status != ContentStatus.published:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return VideoOut.model_validate(row, from_attributes=True)


# ------------------------------------------------------------------- books
@router.get("/books")
def list_books(
    db: Session = Depends(get_db),
    page_per: tuple[int, int] = Depends(pagination),
    q: str | None = Query(None),
):
    page, per_page = page_per
    return _public_list(db, Book, BookOut, page, per_page, q,
                        ["title", "description", "author", "intro"])


@router.get("/books/{item_id}", response_model=BookOut)
def get_book(item_id: int, db: Session = Depends(get_db)):
    row = get_or_404(db, Book, item_id)
    if row.status != ContentStatus.published:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return BookOut.model_validate(row, from_attributes=True)


@router.get("/books/{book_id}/volumes")
def list_book_volumes(
    book_id: int,
    db: Session = Depends(get_db),
    page_per: tuple[int, int] = Depends(pagination),
):
    from ..schemas import BookVolumeOut

    book = get_or_404(db, Book, book_id)
    if book.status != ContentStatus.published:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    page, per_page = page_per
    query = db.query(BookVolume).filter(BookVolume.book_id == book_id).order_by(
        BookVolume.volume_no
    )
    return list_page(query, page, per_page, BookVolumeOut)


# ---------------------------------------------------------------- articles
@router.get("/articles")
def list_articles(
    db: Session = Depends(get_db),
    page_per: tuple[int, int] = Depends(pagination),
    q: str | None = Query(None),
    category: str | None = Query(None),
    source: str | None = Query(None),
):
    page, per_page = page_per
    query = public_only(db.query(Article), Article).order_by(
        Article.created_at.desc(), Article.id.desc()
    )
    if q:
        query = apply_search(
            query, Article, q, ["title", "description", "body", "category", "source"]
        )
    if category:
        query = query.filter(Article.category == category)
    if source:
        query = query.filter(Article.source == source)
    return list_page(query, page, per_page, ArticleOut)


@router.get("/articles/{item_id}", response_model=ArticleOut)
def get_article(item_id: int, db: Session = Depends(get_db)):
    row = get_or_404(db, Article, item_id)
    if row.status != ContentStatus.published:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return ArticleOut.model_validate(row, from_attributes=True)


# ------------------------------------------------------------ testimonials
@router.post("/testimonials/submit", response_model=TestimonialSubmitResponse,
             status_code=201)
def submit_testimonial(payload: TestimonialSubmitRequest,
                       db: Session = Depends(get_db)):
    """Public testimonial submission — no auth. Stored as an unapproved
    draft (status 'draft', the codebase default for pending content);
    it becomes publicly visible only after an admin approves it
    (POST /api/v1/testimonials/{id}/approve). Returns only the new id
    and a confirmation message — no internal fields."""
    row = Testimonial(
        person_name=payload.name,
        designation=payload.designation,
        text=payload.text,
        approved=False,
        status=ContentStatus.draft,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return TestimonialSubmitResponse(
        id=row.id,
        message="Thank you — your testimonial has been received and will "
                "appear after admin approval.",
    )


@router.get("/testimonials")
def list_testimonials(
    db: Session = Depends(get_db),
    page_per: tuple[int, int] = Depends(pagination),
    q: str | None = Query(None),
):
    page, per_page = page_per
    query = (
        public_only(db.query(Testimonial), Testimonial)
        .filter(Testimonial.approved.is_(True))
        .order_by(Testimonial.created_at.desc(), Testimonial.id.desc())
    )
    if q:
        query = apply_search(
            query, Testimonial, q, ["person_name", "designation", "text"]
        )
    return list_page(query, page, per_page, TestimonialOut)


@router.get("/testimonials/{item_id}", response_model=TestimonialOut)
def get_testimonial(item_id: int, db: Session = Depends(get_db)):
    row = get_or_404(db, Testimonial, item_id)
    if row.status != ContentStatus.published or not row.approved:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return TestimonialOut.model_validate(row, from_attributes=True)


# --------------------------------------------------------------- biography
@router.get("/biography")
def list_biography(
    db: Session = Depends(get_db),
    page_per: tuple[int, int] = Depends(pagination),
    q: str | None = Query(None),
):
    page, per_page = page_per
    query = public_only(db.query(BiographyChapter), BiographyChapter).order_by(
        BiographyChapter.sort_order, BiographyChapter.chapter_no
    )
    if q:
        query = apply_search(query, BiographyChapter, q, ["title", "body"])
    return list_page(query, page, per_page, BiographyChapterOut)


@router.get("/biography/{item_id}", response_model=BiographyChapterOut)
def get_biography_chapter(item_id: int, db: Session = Depends(get_db)):
    row = get_or_404(db, BiographyChapter, item_id)
    if row.status != ContentStatus.published:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return BiographyChapterOut.model_validate(row, from_attributes=True)


@router.get("/biography/attachments/list")
def list_biography_attachments(
    db: Session = Depends(get_db),
    page_per: tuple[int, int] = Depends(pagination),
):
    page, per_page = page_per
    query = public_only(
        db.query(BiographyAttachment), BiographyAttachment
    ).order_by(BiographyAttachment.created_at.desc())
    return list_page(query, page, per_page, BiographyAttachmentOut)


@router.get("/biography/attachments/{item_id}", response_model=BiographyAttachmentOut)
def get_biography_attachment(item_id: int, db: Session = Depends(get_db)):
    row = get_or_404(db, BiographyAttachment, item_id)
    if row.status != ContentStatus.published:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return BiographyAttachmentOut.model_validate(row, from_attributes=True)


# ------------------------------------------------------------------ search
@router.get("/search", response_model=SearchResponse)
def search(
    q: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
    limit: int = Query(10, ge=1, le=50),
):
    groups: dict[str, dict] = {}
    for key, (model, out, fields) in SEARCH_FIELDS.items():
        query = public_only(db.query(model), model)
        if key == "testimonials":
            query = query.filter(Testimonial.approved.is_(True))
        pattern = f"%{q}%"
        query = query.filter(
            or_(*[getattr(model, f).ilike(pattern) for f in fields])
        )
        total = query.count()
        rows = query.order_by(model.created_at.desc()).limit(limit).all()
        groups[key] = {
            "items": [out.model_validate(r, from_attributes=True) for r in rows],
            "total": total,
        }
    return groups


# ------------------------------------------------------------------- stats
@router.get("/stats/public")
def public_stats(db: Session = Depends(get_db)):
    def count(model, extra=None):
        query = public_only(db.query(model), model)
        if extra is not None:
            query = query.filter(extra)
        return query.count()

    return {
        "audio": count(AudioItem),
        "videos": count(VideoItem),
        "books": count(Book),
        "articles": count(Article),
        "testimonials": count(Testimonial, Testimonial.approved.is_(True)),
        "biography_chapters": count(BiographyChapter),
        "biography_attachments": count(BiographyAttachment),
    }


