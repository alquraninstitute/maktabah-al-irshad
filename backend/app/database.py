"""SQLAlchemy engine/session + migration runner (numbered SQL files)."""
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from .config import settings

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"

engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def apply_migrations(db_url: str | None = None) -> list[str]:
    """Apply all numbered migrations in order; idempotent via schema_migrations."""
    url = db_url or settings.DATABASE_URL
    eng = create_engine(url, pool_pre_ping=True)
    applied: list[str] = []
    with eng.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS schema_migrations "
                "(version TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"
            )
        )
        done = {
            r[0]
            for r in conn.execute(text("SELECT version FROM schema_migrations"))
        }
        for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
            version = path.stem
            if version in done:
                continue
            conn.execute(text(path.read_text(encoding="utf-8")))
            conn.execute(
                text("INSERT INTO schema_migrations (version) VALUES (:v)"),
                {"v": version},
            )
            applied.append(version)
    eng.dispose()
    return applied
