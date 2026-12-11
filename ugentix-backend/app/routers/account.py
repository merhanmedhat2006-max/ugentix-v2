from fastapi import APIRouter, Depends
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import current_user
from ..errors import ApiError, not_found
from ..models import Notification, User
from ..schemas import ChangePasswordRequest, ProfileUpdate, SettingsPayload
from ..security import hash_password, verify_password
from ..services.data import ser_notification, ser_profile, ser_settings

router = APIRouter(prefix="/api/account", tags=["account"])


@router.get("/profile")
def get_profile(user: User = Depends(current_user)):
    return ser_profile(user)


@router.put("/profile")
def update_profile(body: ProfileUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    other = db.scalar(select(User).where(User.email == body.email, User.user_id != user.user_id))
    if other:
        raise ApiError(409, "email_taken", "An account with this email already exists.")
    user.full_name, user.email = body.full_name, body.email
    db.commit()
    return ser_profile(user)


@router.post("/change-password", status_code=204)
def change_password(body: ChangePasswordRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        raise ApiError(400, "invalid_current_password", "The current password is not correct.")
    user.password_hash = hash_password(body.new_password)
    db.commit()


@router.get("/settings")
def get_settings(user: User = Depends(current_user)):
    return ser_settings(user)


@router.put("/settings")
def save_settings(body: SettingsPayload, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.language = body.language
    user.notification_preferences = body.notification_preferences.model_dump()
    db.commit()
    return ser_settings(user)


@router.get("/notifications")
def list_notifications(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Notification).where(Notification.user_id == user.user_id).order_by(Notification.created_at.desc()))
    return [ser_notification(n) for n in rows]


@router.post("/notifications/read-all", status_code=204)
def read_all(user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(update(Notification).where(Notification.user_id == user.user_id).values(is_read=True))
    db.commit()


@router.post("/notifications/{notification_id}/read", status_code=204)
def read_one(notification_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    n = db.scalar(select(Notification).where(Notification.notification_id == notification_id, Notification.user_id == user.user_id))
    if not n:
        raise not_found("This notification does not exist.")
    n.is_read = True
    db.commit()
