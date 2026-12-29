"""Passwords, sessions and roles."""

import hashlib
import os
import secrets
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import Cookie, Depends, HTTPException, Request, Response
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.db import FailedLogin, LoginSession, Role, SessionLocal, User, now

COOKIE = "session"
SESSION_AGE = timedelta(days=7)
MAX_FAILURES = 5
FAILURE_WINDOW = timedelta(minutes=15)
SECURE_COOKIE = os.getenv("SECURE_COOKIE", "true").lower() == "true"

hasher = PasswordHasher()
# Checked when the e-mail is unknown, so that a wrong e-mail takes as long as a wrong password.
NOBODY = hasher.hash(secrets.token_hex(16))


def get_db():
    with SessionLocal() as db:
        yield db


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def check_login(db: Session, email: str, password: str) -> User:
    since = now() - FAILURE_WINDOW
    failures = db.scalar(select(func.count()).where(FailedLogin.email == email, FailedLogin.at > since))
    if failures >= MAX_FAILURES:
        raise HTTPException(429, "Too many attempts. Try again in 15 minutes.")
    user = db.scalar(select(User).where(User.email == email))
    try:
        hasher.verify(user.password_hash if user else NOBODY, password)
    except VerificationError:
        user = None
    if user is None:
        db.add(FailedLogin(email=email))
        db.commit()
        raise HTTPException(401, "Wrong e-mail or password.")
    db.execute(delete(FailedLogin).where(FailedLogin.email == email))
    return user


def start_session(db: Session, user: User, response: Response) -> None:
    token = secrets.token_urlsafe(32)
    db.execute(delete(LoginSession).where(LoginSession.expires_at < now()))
    db.add(LoginSession(token_hash=digest(token), user_id=user.id, expires_at=now() + SESSION_AGE))
    db.commit()
    response.set_cookie(
        COOKIE,
        token,
        max_age=int(SESSION_AGE.total_seconds()),
        httponly=True,  # scripts on the page cannot read it
        secure=SECURE_COOKIE,
        samesite="lax",
    )


def end_session(db: Session, token: str | None, response: Response) -> None:
    if token:
        db.execute(delete(LoginSession).where(LoginSession.token_hash == digest(token)))
        db.commit()
    response.delete_cookie(COOKIE, httponly=True, secure=SECURE_COOKIE, samesite="lax")


def current_user(db: Session = Depends(get_db), session: str | None = Cookie(None)) -> User:
    found = db.get(LoginSession, digest(session)) if session else None
    if found is None or found.expires_at < now():
        raise HTTPException(401, "Please log in.")
    return found.user


def staff(user: User = Depends(current_user)) -> User:
    if user.role != Role.STAFF:
        raise HTTPException(403, "Staff only.")
    return user


def same_site(request: Request) -> None:
    """Another site can make the browser send our cookie with a form, but it cannot add this header."""
    if (
        request.method not in {"GET", "HEAD", "OPTIONS"}
        and request.headers.get("x-requested-with") != "support-desk"
    ):
        raise HTTPException(403, "Missing X-Requested-With header.")
