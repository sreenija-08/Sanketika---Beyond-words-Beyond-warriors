"""Owner-run tool: set a new password for ONE existing account (use when SMTP password recovery is not available).

    cd E:\\sanketika\\backend
    .\\.venv312\\Scripts\\python.exe scripts\\reset_user_password.py --email you@example.com

* Runs only when YOU start it; Claude never runs it. Nothing is changed unless you type YES.
* The new password is typed at a hidden prompt (never on the command line, never printed, never logged).
* Updates exactly one row: password_hash (bcrypt) and token_version + 1, so tokens issued before the change stop working. The account, name, email, history and id are untouched.
* Uses the database configured in backend/.env (the same one the backend uses).
"""
import argparse
import getpass
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import logging  # noqa: E402
logging.disable(logging.CRITICAL)

from app.core.security import get_password_hash  # noqa: E402
from app.database.session import SessionLocal  # noqa: E402
from app.models.user import User  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Set a new password for one existing SANKETIKA account.")
    ap.add_argument("--email", required=True, help="e-mail address of the existing account")
    a = ap.parse_args()
    email = a.email.strip().lower()

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            print("No account with that e-mail address exists. Nothing was changed.")
            return 1
        local, _, domain = user.email.partition("@")
        print(f"Account found: id {user.id}, name '{user.name}', e-mail {local[:2]}***@{domain}, created {user.created_at:%Y-%m-%d}.")
        print("This will replace the password of THIS account only and sign out its existing sessions.")
        pw1 = getpass.getpass("New password (8-128 characters, hidden): ")
        pw2 = getpass.getpass("Repeat the new password: ")
        if pw1 != pw2:
            print("The two entries differ. Nothing was changed.")
            return 1
        if not (8 <= len(pw1) <= 128):
            print("The password must be 8 to 128 characters. Nothing was changed.")
            return 1
        if input("Type YES (capitals) to change this account's password: ").strip() != "YES":
            print("Cancelled. Nothing was changed.")
            return 1
        user.password_hash = get_password_hash(pw1)
        user.token_version = int(user.token_version or 1) + 1
        db.commit()
        print("Done. Log in at the website with the new password.")
        return 0
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        print(f"Failed ({type(exc).__name__}); nothing was changed.")
        return 2
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
