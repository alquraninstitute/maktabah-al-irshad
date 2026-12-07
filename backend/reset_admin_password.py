"""Reset an admin password from the server (the secure path).

There is NO email-based password reset in this project. If the admin
password is lost, run this script on the server (it needs backend/.env):

    python3 reset_admin_password.py <username>            # generates a new random password
    python3 reset_admin_password.py <username> <password> # sets the given password (min 8 chars)

The new password is printed once to stdout. Change it after logging in.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from setup import generate_password  # noqa: E402
from app import auth  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models import User  # noqa: E402


def main() -> None:
    if len(sys.argv) < 2 or len(sys.argv) > 3:
        print(__doc__)
        sys.exit(2)
    username = sys.argv[1]
    password = sys.argv[2] if len(sys.argv) == 3 else generate_password()
    if len(password) < 8:
        print("Error: password must be at least 8 characters.")
        sys.exit(1)
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == username).first()
        if user is None:
            print(f"Error: no such user '{username}'.")
            sys.exit(1)
        user.password_hash = auth.hash_password(password)
        db.commit()
        print(f"Password reset for user '{username}'.")
        print(f"New password (shown ONCE): {password}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
