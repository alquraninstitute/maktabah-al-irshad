"""Backup helpers (used by scripts/backup.sh / restore.sh documentation)."""
import datetime
import json
from pathlib import Path

BACKUP_DIR = Path(__file__).resolve().parent.parent / "backups"
KEEP_LAST = 7


def list_backups() -> list[Path]:
    if not BACKUP_DIR.exists():
        return []
    return sorted(BACKUP_DIR.glob("maktaba_al_irshad_*.dump"), reverse=True)


def prune_old_backups(keep: int = KEEP_LAST) -> list[Path]:
    removed = []
    for old in list_backups()[keep:]:
        old.unlink()
        removed.append(old)
    return removed


def build_storage_manifest(db=None) -> dict:
    """Inventory of stored objects + database file rows.

    - "objects": every object on the storage backend (local disk or R2),
      with key, logical DB path, size, etag, last-modified, and the SHA-256
      from the database when a file row matches that logical path.
    - "database_files": every uploaded_files row (the metadata the DB
      dump restores), with its logical path and SHA-256.
    - "missing_from_storage": DB rows whose file is not on the backend
      (the restore checklist — re-upload these from a local copy).

    The DB dump (scripts/backup.sh) is the source of truth for metadata;
    this manifest proves which objects actually exist in R2, so a restore
    can be verified object by object. No paid service is involved.
    """
    from .storage import get_storage, key_to_logical
    from .uploads import resolve_stored_rel

    storage = get_storage()
    objects = []
    for obj in storage.list_objects():
        objects.append({
            "key": obj.key,
            "logical_path": key_to_logical(obj.key),
            "size_bytes": obj.size,
            "etag": obj.etag,
            "last_modified": obj.last_modified,
            "sha256": None,
        })
    db_files = []
    if db is not None:
        from .models import UploadedFile

        for row in db.query(UploadedFile).order_by(UploadedFile.id).all():
            # Resolve the true location: single-upload rows live under the
            # upload-type dir (e.g. book_pdf), bulk rows under the section
            # dir — deriving from the section alone flags false "missing"
            # entries (see resolve_stored_rel).
            db_files.append({
                "id": row.id,
                "section": row.section,
                "filename": row.filename,
                "original_path": row.original_path,
                "logical_path": resolve_stored_rel(row.section, row.original_path),
                "size_bytes": row.size_bytes,
                "sha256": row.sha256,
                "linked_type": row.linked_type,
                "linked_id": row.linked_id,
            })
    by_path = {f["logical_path"]: f["sha256"] for f in db_files}
    for obj in objects:
        obj["sha256"] = by_path.get(obj["logical_path"])
    known = {o["logical_path"] for o in objects}
    missing = [f for f in db_files if f["logical_path"] not in known]
    return {
        "generated_at": datetime.datetime.now(
            datetime.timezone.utc).isoformat(),
        "backend": storage.backend,
        "object_count": len(objects),
        "total_bytes": sum(o["size_bytes"] for o in objects),
        "objects": objects,
        "database_files": db_files,
        "missing_from_storage": missing,
    }


def write_storage_manifest(db=None) -> Path:
    """Write the manifest to backend/backups/storage-manifest-<ts>.json
    (keeps the last 7). Returns the file path."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S")
    out = BACKUP_DIR / f"storage-manifest-{ts}.json"
    out.write_text(
        json.dumps(build_storage_manifest(db), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    for old in sorted(
        BACKUP_DIR.glob("storage-manifest-*.json"), reverse=True
    )[KEEP_LAST:]:
        old.unlink()
    return out

