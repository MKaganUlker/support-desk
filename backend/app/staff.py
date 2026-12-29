"""Creates a staff account and prints a new password once: python -m app.staff ada@example.com "Ada" """

import secrets
import sys

from sqlalchemy import select

from app.auth import hasher
from app.db import Role, SessionLocal, User


def create(email: str, name: str, password: str | None = None) -> str:
    password = password or secrets.token_urlsafe(12)
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == email.lower())):
            sys.exit(f"{email} already has an account")
        db.add(User(email=email.lower(), name=name, role=Role.STAFF, password_hash=hasher.hash(password)))
        db.commit()
    return password


if __name__ == "__main__":
    print("Password:", create(sys.argv[1], sys.argv[2]))
