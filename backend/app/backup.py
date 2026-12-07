"""Backup helpers (used by scripts/backup.sh / restore.sh documentation)."""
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
