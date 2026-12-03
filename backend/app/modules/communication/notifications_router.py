from datetime import datetime
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUserContext, get_current_user, require_permissions
from app.db.base import utcnow
from app.db.session import get_db
from app.modules.communication.notification_models import (
    Notification,
    NotificationRecipient,
    WebPushSubscription,
)
from app.modules.iam.models import ParentProfile, ParentStudentLink, User, UserRole
from app.modules.iam.models import Role
from app.modules.organization.models import ClassEnrollment

router = APIRouter(prefix="/api/v1/notifications", tags=["Mod 15: Thông báo & Web Push"])


class BroadcastNotificationRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    body: str = Field(..., min_length=2)
    category: str = "announcement"
    target_scope: str = Field(default="school", pattern=r"^(school|class|parents|teachers|user)$")
    class_id: uuid.UUID | None = None
    target_user_ids: list[uuid.UUID] | None = None
    action_url: str | None = None


class WebPushSubscribeRequest(BaseModel):
    endpoint: str
    p256dh: str
    auth_key: str
    user_agent: str | None = None


async def dispatch_notification(
    db: AsyncSession,
    *,
    title: str,
    body: str,
    category: str,
    recipient_user_ids: list[uuid.UUID],
    sender_user_id: uuid.UUID | None = None,
    target_scope: str = "targeted",
    action_url: str | None = None,
    metadata_json: dict | None = None,
) -> Notification:
    notif = Notification(
        title=title,
        body=body,
        category=category,
        target_scope=target_scope,
        sender_user_id=sender_user_id,
        action_url=action_url,
        metadata_json=metadata_json,
    )
    db.add(notif)
    await db.flush()

    unique_ids = list(dict.fromkeys(recipient_user_ids))
    now = utcnow()
    for uid in unique_ids:
        db.add(
            NotificationRecipient(
                notification_id=notif.id,
                user_id=uid,
                push_sent_at=now,
            )
        )
    await db.flush()
    return notif


async def get_parent_user_ids_for_student(db: AsyncSession, student_id: uuid.UUID) -> list[uuid.UUID]:
    rows = (
        await db.execute(
            select(ParentProfile.user_id)
            .join(ParentStudentLink, ParentStudentLink.parent_id == ParentProfile.id)
            .where(ParentStudentLink.student_id == student_id, ParentProfile.user_id.is_not(None))
        )
    ).scalars().all()
    return [uid for uid in rows if uid is not None]


@router.post("/broadcast", status_code=status.HTTP_201_CREATED)
async def broadcast_notification(
    payload: BroadcastNotificationRequest,
    actor: CurrentUserContext = Depends(require_permissions("notifications:broadcast")),
    db: AsyncSession = Depends(get_db),
):
    recipient_ids: list[uuid.UUID] = []
    if payload.target_user_ids:
        recipient_ids = payload.target_user_ids
    elif payload.target_scope == "class" and payload.class_id:
        # Notify parents of students in class
        rows = (
            await db.execute(
                select(ParentProfile.user_id)
                .join(ParentStudentLink, ParentStudentLink.parent_id == ParentProfile.id)
                .join(ClassEnrollment, ClassEnrollment.student_id == ParentStudentLink.student_id)
                .where(
                    ClassEnrollment.class_id == payload.class_id,
                    ClassEnrollment.status == "active",
                    ParentProfile.user_id.is_not(None),
                )
            )
        ).scalars().all()
        recipient_ids = [uid for uid in rows if uid is not None]
    elif payload.target_scope == "teachers":
        rows = (
            await db.execute(
                select(UserRole.user_id)
                .join(Role, Role.id == UserRole.role_id)
                .where(Role.code.in_(["homeroom_teacher", "subject_teacher", "head_of_dept"]))
            )
        ).scalars().all()
        recipient_ids = list(rows)
    elif payload.target_scope == "parents":
        rows = (
            await db.execute(
                select(ParentProfile.user_id).where(ParentProfile.user_id.is_not(None))
            )
        ).scalars().all()
        recipient_ids = [uid for uid in rows if uid is not None]
    else:
        rows = (
            await db.execute(select(User.id).where(User.deleted_at.is_(None), User.is_active.is_(True)))
        ).scalars().all()
        recipient_ids = list(rows)

    notif = await dispatch_notification(
        db,
        title=payload.title,
        body=payload.body,
        category=payload.category,
        recipient_user_ids=recipient_ids,
        sender_user_id=actor.user_id,
        target_scope=payload.target_scope,
        action_url=payload.action_url,
    )
    await db.commit()
    return {"id": str(notif.id), "recipients_count": len(set(recipient_ids))}


@router.get("/me")
async def my_notifications(
    current_user: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(NotificationRecipient, Notification)
            .join(Notification, Notification.id == NotificationRecipient.notification_id)
            .where(NotificationRecipient.user_id == current_user.user_id)
            .order_by(Notification.created_at.desc())
            .limit(50)
        )
    ).all()
    return [
        {
            "id": str(n.id),
            "recipient_id": str(nr.id),
            "title": n.title,
            "body": n.body,
            "category": n.category,
            "action_url": n.action_url,
            "read_at": nr.read_at,
            "created_at": n.created_at,
        }
        for nr, n in rows
    ]


@router.post("/{notification_id}/read")
async def mark_notification_read(
    notification_id: uuid.UUID,
    current_user: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    nr = (
        await db.execute(
            select(NotificationRecipient).where(
                NotificationRecipient.notification_id == notification_id,
                NotificationRecipient.user_id == current_user.user_id,
            )
        )
    ).scalar_one_or_none()
    if nr and nr.read_at is None:
        nr.read_at = utcnow()
        await db.commit()
    return {"status": "ok"}


@router.get("/{notification_id}/stats")
async def notification_read_stats(
    notification_id: uuid.UUID,
    _: CurrentUserContext = Depends(require_permissions("notifications:broadcast")),
    db: AsyncSession = Depends(get_db),
):
    total = (
        await db.execute(
            select(func.count(NotificationRecipient.id)).where(
                NotificationRecipient.notification_id == notification_id
            )
        )
    ).scalar_one()
    read_count = (
        await db.execute(
            select(func.count(NotificationRecipient.id)).where(
                NotificationRecipient.notification_id == notification_id,
                NotificationRecipient.read_at.is_not(None),
            )
        )
    ).scalar_one()
    return {
        "notification_id": str(notification_id),
        "total_recipients": int(total),
        "read_count": int(read_count),
        "read_rate_percent": round((read_count / total) * 100, 1) if total else 0.0,
    }


@router.post("/web-push/subscribe")
async def subscribe_web_push(
    payload: WebPushSubscribeRequest,
    current_user: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    existing = (
        await db.execute(select(WebPushSubscription).where(WebPushSubscription.endpoint == payload.endpoint))
    ).scalar_one_or_none()
    if existing:
        existing.user_id = current_user.user_id
        existing.p256dh = payload.p256dh
        existing.auth_key = payload.auth_key
    else:
        db.add(
            WebPushSubscription(
                user_id=current_user.user_id,
                endpoint=payload.endpoint,
                p256dh=payload.p256dh,
                auth_key=payload.auth_key,
                user_agent=payload.user_agent,
            )
        )
    await db.commit()
    return {"status": "subscribed"}
