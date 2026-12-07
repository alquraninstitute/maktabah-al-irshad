"""Shared CRUD helpers for the six content sections."""
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from ..activity import log_activity
from ..models import ContentStatus
from ..schemas import page_envelope


def apply_search(query, model, q: str | None, fields: list[str]):
    if q:
        from sqlalchemy import or_

        pattern = f"%{q}%"
        query = query.filter(
            or_(*[getattr(model, f).ilike(pattern) for f in fields])
        )
    return query


def list_page(query, page: int, per_page: int, out_schema) -> dict:
    total = query.count()
    rows = query.offset((page - 1) * per_page).limit(per_page).all()
    items = [out_schema.model_validate(r, from_attributes=True) for r in rows]
    return page_envelope(items, total, page, per_page)


def get_or_404(db: Session, model, item_id: int):
    row = db.get(model, item_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Not found"
        )
    return row


def _entity_label(model) -> str:
    return getattr(model, "__tablename__", model.__name__)


def _row_title(row) -> str | None:
    return getattr(row, "title", None) or getattr(row, "person_name", None)


def create_item(db: Session, model, data: dict, out_schema, actor=None):
    row = model(**data)
    db.add(row)
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc
    db.refresh(row)
    if actor is not None:
        log_activity(db, actor, "create", _entity_label(model), row.id,
                     _row_title(row))
    return out_schema.model_validate(row, from_attributes=True)


def update_item(db: Session, model, item_id: int, data: dict, out_schema, actor=None):
    row = get_or_404(db, model, item_id)
    old_status = getattr(row, "status", None)
    for key, value in data.items():
        if value is not None:
            setattr(row, key, value)
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc
    db.refresh(row)
    if actor is not None:
        new_status = getattr(row, "status", None)
        if "status" in data and new_status != old_status:
            action = (
                "publish"
                if new_status == ContentStatus.published
                else "status_change"
            )
            detail = f"status: {old_status} -> {new_status}"
            if _row_title(row):
                detail = f"{_row_title(row)} ({detail})"
            log_activity(db, actor, action, _entity_label(model), row.id, detail)
        else:
            log_activity(db, actor, "update", _entity_label(model), row.id,
                         _row_title(row))
    return out_schema.model_validate(row, from_attributes=True)


def delete_item(db: Session, model, item_id: int, actor=None) -> None:
    row = get_or_404(db, model, item_id)
    # Editors may delete drafts, but never published content — that is an
    # admin-only destructive action.
    if (
        actor is not None
        and getattr(actor, "role", None) != "admin"
        and getattr(row, "status", None) == ContentStatus.published
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an admin can delete published content",
        )
    title = _row_title(row)
    db.delete(row)
    db.commit()
    if actor is not None:
        log_activity(db, actor, "delete", _entity_label(model), item_id, title)


def public_only(query, model):
    """Public reads must only ever return published items."""
    return query.filter(model.status == ContentStatus.published)
