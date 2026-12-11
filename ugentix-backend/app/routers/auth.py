import logging
from datetime import timedelta

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..errors import ApiError
from ..models import PasswordReset, User
from ..schemas import ForgotPasswordRequest, LoginRequest, ResetPasswordRequest, SignupRequest
from ..security import create_access_token, hash_password, hash_reset_token, new_reset_token, verify_password
from ..services.data import ser_user
from ..timeutil import utcnow

router = APIRouter(prefix="/api/auth", tags=["auth"])
log = logging.getLogger("ugentix.auth")


@router.post("/signup", status_code=201)
def signup(body: SignupRequest, db: Session = Depends(get_db)):
    if settings.admin_email:
        raise ApiError(403, "signup_disabled",
                       "This deployment has one account. Sign in with it instead of creating a new one.")
    if settings.signup_invite_code and body.invite_code != settings.signup_invite_code:
        raise ApiError(403, "invite_required", "Signing up needs an invite code. Ask the site owner for one.")
    if db.scalar(select(User).where(User.email == body.email)):
        raise ApiError(409, "email_taken", "An account with this email already exists.")
    user = User(full_name=body.full_name, email=body.email, password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    return {"user": ser_user(user), "access_token": create_access_token(user.user_id), "token_type": "bearer"}


@router.post("/login")
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email))
    if not user or not verify_password(body.password, user.password_hash):
        raise ApiError(401, "invalid_credentials", "The email or password is not correct.")
    return {"user": ser_user(user), "access_token": create_access_token(user.user_id, body.remember_me), "token_type": "bearer"}


@router.post("/forgot-password")
def forgot_password(body: ForgotPasswordRequest, db: Session = Depends(get_db)):
    """Always answers the same way, so it cannot be used to discover which emails have accounts.
    There is no email service yet: the reset token is written to the server log (and returned only if
    EXPOSE_RESET_TOKEN=true, for local development)."""
    user = db.scalar(select(User).where(User.email == body.email))
    result: dict = {"status": "ok"}
    if user:
        token = new_reset_token()
        db.add(PasswordReset(user_id=user.user_id, token_hash=hash_reset_token(token),
                             expires_at=utcnow() + timedelta(minutes=settings.reset_token_minutes)))
        db.commit()
        log.warning("PASSWORD RESET TOKEN for %s: %s (no email service configured)", user.email, token)
        if settings.expose_reset_token:
            result["reset_token"] = token
    return result


@router.post("/reset-password")
def reset_password(body: ResetPasswordRequest, db: Session = Depends(get_db)):
    row = db.scalar(select(PasswordReset).where(PasswordReset.token_hash == hash_reset_token(body.reset_token)))
    if not row or row.used or row.expires_at < utcnow():
        raise ApiError(400, "invalid_or_expired_token", "This reset link is invalid or has expired.")
    user = db.get(User, row.user_id)
    user.password_hash = hash_password(body.new_password)
    row.used = True
    db.commit()
    return {"status": "ok"}
