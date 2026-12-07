"""First-time setup: apply migrations and seed the admin user.

- Applies all migrations in backend/migrations/ (idempotent).
- Creates the admin user from ADMIN_USERNAME in backend/.env (default
  "admin") with a GENERATED random password, printed ONCE to stdout.
  The owner must change it via POST /api/v1/auth/change-password.
- Re-running is safe: if the admin already exists, nothing is changed and
  no password is printed.

Usage:  python3 setup.py        (from backend/)
"""
import secrets
import string
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from app import auth  # noqa: E402
from app.config import settings  # noqa: E402
from app.database import SessionLocal, apply_migrations  # noqa: E402
from app.models import User  # noqa: E402


def generate_password(length: int = 20) -> str:
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def main() -> None:
    applied = apply_migrations()
    print(f"Migrations applied: {applied if applied else 'none (already up to date)'}")
    db = SessionLocal()
    try:
        username = settings.ADMIN_USERNAME
        existing = db.query(User).filter(User.username == username).first()
        if existing:
            print(f"Admin user '{username}' already exists — password unchanged.")
            return
        password = generate_password()
        user = User(
            username=username,
            password_hash=auth.hash_password(password),
            role="admin",
        )
        db.add(user)
        db.commit()
        print("=" * 60)
        print(f"Admin user created: {username}")
        print(f"Admin password (shown ONCE — save it now): {password}")
        print("Change it after first login:")
        print("  POST /api/v1/auth/change-password")
        print("=" * 60)
    finally:
        db.close()


if __name__ == "__main__":
    main()
