"""The one account a public deployment runs with, created from the environment.

A Space or any public URL without this is an open crawler: anybody can sign up and make the server drive a browser at
a target of their choosing. When UGENTIX_ADMIN_EMAIL and UGENTIX_ADMIN_PASSWORD are set, that account is created on
first start and open signup is closed.
"""
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import User
from ..security import hash_password  # the same hasher the login endpoint checks against

log = logging.getLogger("ugentix.bootstrap")

MIN_PASSWORD = 8


def ensure_admin(db: Session) -> str | None:
    """Create the configured account if it is missing. Returns its email, or None when none is configured."""
    from ..config import settings

    email = settings.admin_email
    password = settings.admin_password
    if not email or not password:
        return None
    if len(password) < MIN_PASSWORD:
        log.error("UGENTIX_ADMIN_PASSWORD is shorter than %d characters; the account was not created.", MIN_PASSWORD)
        return None
    if db.scalar(select(User).where(User.email == email)) is not None:
        return email
    db.add(User(full_name=settings.admin_name, email=email, password_hash=hash_password(password)))
    db.commit()
    log.info("Created the single account %s from the environment.", email)
    return email
