"""Configuration — reads backend/.env via Python (never source it in bash)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def load_env(path: Path | None = None) -> None:
    """Load KEY=VALUE lines from a .env file into os.environ (no override)."""
    env_path = path or (BASE_DIR / ".env")
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env()


def _normalize_db_url(url: str) -> str:
    """Accept postgres:// and postgresql:// URLs (the form hosted providers
    such as Render / Neon / Railway hand out) and use the installed
    psycopg3 driver. A bare postgresql:// would otherwise make SQLAlchemy
    default to psycopg2, which is not installed."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


class Settings:
    DATABASE_URL: str = _normalize_db_url(
        os.environ.get(
            "DATABASE_URL",
            "postgresql://maktaba@localhost:5432/maktaba_al_irshad",
        )
    )
    TEST_DATABASE_URL: str = _normalize_db_url(
        os.environ.get("TEST_DATABASE_URL", "")
    )
    JWT_SECRET: str = os.environ.get("JWT_SECRET", "")
    JWT_ALGORITHM: str = os.environ.get("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
        os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "480")
    )
    ADMIN_USERNAME: str = os.environ.get("ADMIN_USERNAME", "admin")
    UPLOAD_DIR: Path = Path(
        os.environ.get("UPLOAD_DIR", str(BASE_DIR / "uploads"))
    )
    ALLOWED_ORIGINS: list[str] = [
        o.strip()
        for o in os.environ.get(
            "ALLOWED_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000"
        ).split(",")
        if o.strip()
    ]


settings = Settings()

if not settings.JWT_SECRET or len(settings.JWT_SECRET) < 32:
    raise RuntimeError(
        "JWT_SECRET must be set in backend/.env and be at least 32 characters."
    )
