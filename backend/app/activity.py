"""Admin activity log helper (audit trail for the admin panel).

Every admin write (CRUD, publish/status change, approve/reject, uploads,
file delete/replace, user management, reorder) records one row. Passwords
are never logged — callers pass only safe detail strings.
"""
from sqlalchemy.orm import Session

from .models import AdminActivity, User


def log_activity(
    db: Session,
    user: User | None,
    action: str,
    entity_type: str | None = None,
    entity_id: int | None = None,
    detail: str | None = None,
) -> AdminActivity:
    """Append one activity row. Commits immediately so the entry survives
    even if the caller's later work fails; failures here never break the
    caller's request (logged rows are best-effort)."""
    row = AdminActivity(
        user_id=user.id if user is not None else None,
        username=user.username if user is not None else None,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        detail=detail,
    )
    try:
        db.add(row)
        db.commit()
    except Exception:
        db.rollback()
    return row
