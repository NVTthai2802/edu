from typing import Any
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUserContext, get_current_user, require_permissions
from app.db.base import utcnow
from app.db.session import get_db
from app.modules.communication.models import (
    Conversation,
    ConversationParticipant,
    Message,
    NewsComment,
    NewsPost,
    SupportTicket,
    Survey,
    SurveyResponse,
)
from app.modules.communication.ws import broadcast_to_users
from app.modules.iam.models import User

router = APIRouter(prefix="/api/v1", tags=["Mod 18 & 22: Giao tiếp, Chat WS, Ticket, Tin tức, Khảo sát"])


class ConversationCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    class_id: uuid.UUID | None = None
    participant_user_ids: list[uuid.UUID]


class MessageCreate(BaseModel):
    body: str = Field(..., min_length=1)


class TicketCreate(BaseModel):
    student_id: uuid.UUID | None = None
    department: str = Field(default="hanh_chinh", pattern=r"^(giao_vu|hanh_chinh|y_te|bep_kho|bgh)$")
    subject: str = Field(..., min_length=2, max_length=255)
    description: str = Field(..., min_length=3)


class TicketStatusPatch(BaseModel):
    status: str = Field(..., pattern=r"^(open|in_progress|resolved|closed)$")
    resolution_note: str | None = None


class NewsPostCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    summary: str | None = None
    content: str = Field(..., min_length=5)
    scope: str = Field(default="school", pattern=r"^(school|class)$")
    class_id: uuid.UUID | None = None


class NewsCommentCreate(BaseModel):
    content: str = Field(..., min_length=2)


class SurveyCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    description: str | None = None
    target_audience: str = Field(default="parents", pattern=r"^(parents|teachers|all)$")
    questions: list[dict[str, Any]]


class SurveyResponseCreate(BaseModel):
    answers: dict[str, str]


# ---------------------------------------------------------------------------
# Chat Realtime (WebSocket + REST)
# ---------------------------------------------------------------------------
@router.get("/conversations")
async def list_conversations(
    current_user: CurrentUserContext = Depends(require_permissions("chat:use")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(Conversation)
            .join(ConversationParticipant, ConversationParticipant.conversation_id == Conversation.id)
            .where(ConversationParticipant.user_id == current_user.user_id)
            .order_by(Conversation.last_message_at.desc().nullslast(), Conversation.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": str(c.id),
            "title": c.title,
            "conversation_type": c.conversation_type,
            "last_message_at": c.last_message_at,
        }
        for c in rows
    ]


@router.post("/conversations", status_code=status.HTTP_201_CREATED)
async def create_conversation(
    payload: ConversationCreate,
    current_user: CurrentUserContext = Depends(require_permissions("chat:use")),
    db: AsyncSession = Depends(get_db),
):
    conv = Conversation(
        title=payload.title,
        class_id=payload.class_id,
        conversation_type="group" if len(payload.participant_user_ids) > 2 else "parent_teacher",
    )
    db.add(conv)
    await db.flush()
    uids = list(dict.fromkeys([current_user.user_id, *payload.participant_user_ids]))
    for uid in uids:
        db.add(ConversationParticipant(conversation_id=conv.id, user_id=uid))
    await db.commit()
    return {"id": str(conv.id), "title": conv.title}


@router.get("/conversations/{conversation_id}/messages")
async def list_messages(
    conversation_id: uuid.UUID,
    current_user: CurrentUserContext = Depends(require_permissions("chat:use")),
    db: AsyncSession = Depends(get_db),
):
    part = (
        await db.execute(
            select(ConversationParticipant).where(
                ConversationParticipant.conversation_id == conversation_id,
                ConversationParticipant.user_id == current_user.user_id,
            )
        )
    ).scalar_one_or_none()
    if part is None and not current_user.has_any_role("admin_bgh"):
        raise HTTPException(status_code=403, detail="Bạn không tham gia cuộc hội thoại này.")

    rows = (
        await db.execute(
            select(Message, User)
            .join(User, User.id == Message.sender_user_id)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.asc())
        )
    ).all()
    return [
        {
            "id": str(m.id),
            "conversation_id": str(m.conversation_id),
            "sender_user_id": str(m.sender_user_id),
            "sender_name": u.full_name,
            "body": m.body,
            "created_at": m.created_at,
        }
        for m, u in rows
    ]


@router.post("/conversations/{conversation_id}/messages", status_code=status.HTTP_201_CREATED)
async def send_message(
    conversation_id: uuid.UUID,
    payload: MessageCreate,
    current_user: CurrentUserContext = Depends(require_permissions("chat:use")),
    db: AsyncSession = Depends(get_db),
):
    part = (
        await db.execute(
            select(ConversationParticipant).where(
                ConversationParticipant.conversation_id == conversation_id,
                ConversationParticipant.user_id == current_user.user_id,
            )
        )
    ).scalar_one_or_none()
    if part is None and not current_user.has_any_role("admin_bgh"):
        raise HTTPException(status_code=403, detail="Không có quyền gửi tin nhắn trong hội thoại này.")

    conv = await db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Hội thoại không tồn tại.")

    msg = Message(
        conversation_id=conversation_id,
        sender_user_id=current_user.user_id,
        body=payload.body,
    )
    conv.last_message_at = utcnow()
    db.add(msg)
    await db.commit()
    await db.refresh(msg)

    participant_ids = list(
        (
            await db.execute(
                select(ConversationParticipant.user_id).where(
                    ConversationParticipant.conversation_id == conversation_id
                )
            )
        ).scalars().all()
    )
    await broadcast_to_users(
        participant_ids,
        {
            "type": "chat_message",
            "conversation_id": str(conversation_id),
            "message": {
                "id": str(msg.id),
                "sender_user_id": str(current_user.user_id),
                "sender_name": current_user.full_name,
                "body": msg.body,
                "created_at": msg.created_at.isoformat(),
            },
        },
    )
    return {"id": str(msg.id), "body": msg.body, "created_at": msg.created_at}


# ---------------------------------------------------------------------------
# Support Tickets
# ---------------------------------------------------------------------------
@router.get("/tickets")
async def list_tickets(
    current_user: CurrentUserContext = Depends(require_permissions("tickets:read")),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(SupportTicket, User)
        .join(User, User.id == SupportTicket.requester_user_id)
        .order_by(SupportTicket.created_at.desc())
    )
    if current_user.has_any_role("parent") and not current_user.has_permission("tickets:resolve"):
        stmt = stmt.where(SupportTicket.requester_user_id == current_user.user_id)
    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": str(t.id),
            "requester_name": u.full_name,
            "department": t.department,
            "subject": t.subject,
            "description": t.description,
            "status": t.status,
            "resolution_note": t.resolution_note,
            "created_at": t.created_at,
        }
        for t, u in rows
    ]


@router.post("/tickets", status_code=status.HTTP_201_CREATED)
async def create_ticket(
    payload: TicketCreate,
    current_user: CurrentUserContext = Depends(require_permissions("tickets:create")),
    db: AsyncSession = Depends(get_db),
):
    t = SupportTicket(
        requester_user_id=current_user.user_id,
        student_id=payload.student_id,
        department=payload.department,
        subject=payload.subject,
        description=payload.description,
        status="open",
    )
    db.add(t)
    await db.commit()
    await db.refresh(t)
    return {"id": str(t.id), "status": t.status}


@router.patch("/tickets/{ticket_id}/status")
async def update_ticket_status(
    ticket_id: uuid.UUID,
    payload: TicketStatusPatch,
    actor: CurrentUserContext = Depends(require_permissions("tickets:resolve")),
    db: AsyncSession = Depends(get_db),
):
    t = await db.get(SupportTicket, ticket_id)
    if not t:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiếu hỗ trợ.")
    t.status = payload.status
    t.resolution_note = payload.resolution_note
    t.assigned_to_user_id = actor.user_id
    await db.commit()
    return {"id": str(t.id), "status": t.status}


# ---------------------------------------------------------------------------
# News Posts & Comment Moderation
# ---------------------------------------------------------------------------
@router.get("/news")
async def list_news_posts(
    current_user: CurrentUserContext = Depends(require_permissions("news:read")),
    db: AsyncSession = Depends(get_db),
):
    posts = (
        await db.execute(
            select(NewsPost, User)
            .join(User, User.id == NewsPost.author_user_id)
            .order_by(NewsPost.created_at.desc())
        )
    ).all()
    can_moderate = current_user.has_permission("news:write")
    result = []
    for post, author in posts:
        c_stmt = (
            select(NewsComment, User)
            .join(User, User.id == NewsComment.author_user_id)
            .where(NewsComment.post_id == post.id)
            .order_by(NewsComment.created_at.asc())
        )
        if not can_moderate:
            c_stmt = c_stmt.where(NewsComment.moderation_status == "approved")
        comments = (await db.execute(c_stmt)).all()
        result.append(
            {
                "id": str(post.id),
                "title": post.title,
                "summary": post.summary,
                "content": post.content,
                "scope": post.scope,
                "author_name": author.full_name,
                "published_at": post.published_at,
                "comments": [
                    {
                        "id": str(cm.id),
                        "author_name": cu.full_name,
                        "content": cm.content,
                        "moderation_status": cm.moderation_status,
                        "created_at": cm.created_at,
                    }
                    for cm, cu in comments
                ],
            }
        )
    return result


@router.post("/news", status_code=status.HTTP_201_CREATED)
async def create_news_post(
    payload: NewsPostCreate,
    actor: CurrentUserContext = Depends(require_permissions("news:write")),
    db: AsyncSession = Depends(get_db),
):
    post = NewsPost(
        title=payload.title,
        summary=payload.summary,
        content=payload.content,
        scope=payload.scope,
        class_id=payload.class_id,
        author_user_id=actor.user_id,
        published_at=utcnow(),
    )
    db.add(post)
    await db.commit()
    await db.refresh(post)
    return {"id": str(post.id), "title": post.title}


@router.post("/news/{post_id}/comments", status_code=status.HTTP_201_CREATED)
async def create_news_comment(
    post_id: uuid.UUID,
    payload: NewsCommentCreate,
    current_user: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    post = await db.get(NewsPost, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài viết.")
    cm = NewsComment(
        post_id=post_id,
        author_user_id=current_user.user_id,
        content=payload.content,
        moderation_status="approved" if current_user.has_permission("news:write") else "pending",
    )
    db.add(cm)
    await db.commit()
    await db.refresh(cm)
    return {"id": str(cm.id), "moderation_status": cm.moderation_status}


@router.patch("/news/comments/{comment_id}/moderate")
async def moderate_news_comment(
    comment_id: uuid.UUID,
    decision: str = Query(default="approved", pattern=r"^(approved|rejected)$"),
    actor: CurrentUserContext = Depends(require_permissions("news:write")),
    db: AsyncSession = Depends(get_db),
):
    cm = await db.get(NewsComment, comment_id)
    if not cm:
        raise HTTPException(status_code=404, detail="Không tìm thấy bình luận.")
    cm.moderation_status = decision
    cm.moderated_by_user_id = actor.user_id
    await db.commit()
    return {"id": str(cm.id), "moderation_status": cm.moderation_status}


# ---------------------------------------------------------------------------
# Module 18: Khảo sát & Tổng hợp biểu đồ tự động
# ---------------------------------------------------------------------------
@router.get("/surveys")
async def list_surveys(
    _: CurrentUserContext = Depends(require_permissions("surveys:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(Survey).order_by(Survey.created_at.desc()))).scalars().all()
    return [
        {
            "id": str(s.id),
            "title": s.title,
            "description": s.description,
            "target_audience": s.target_audience,
            "questions": s.questions_json,
            "status": s.status,
        }
        for s in rows
    ]


@router.post("/surveys", status_code=status.HTTP_201_CREATED)
async def create_survey(
    payload: SurveyCreate,
    _: CurrentUserContext = Depends(require_permissions("surveys:write")),
    db: AsyncSession = Depends(get_db),
):
    s = Survey(
        title=payload.title,
        description=payload.description,
        target_audience=payload.target_audience,
        questions_json=payload.questions,
        status="active",
    )
    db.add(s)
    await db.commit()
    await db.refresh(s)
    return {"id": str(s.id), "title": s.title}


@router.post("/surveys/{survey_id}/responses", status_code=status.HTTP_201_CREATED)
async def submit_survey_response(
    survey_id: uuid.UUID,
    payload: SurveyResponseCreate,
    current_user: CurrentUserContext = Depends(require_permissions("surveys:respond")),
    db: AsyncSession = Depends(get_db),
):
    s = await db.get(Survey, survey_id)
    if not s:
        raise HTTPException(status_code=404, detail="Khảo sát không tồn tại.")

    existing = (
        await db.execute(
            select(SurveyResponse).where(
                SurveyResponse.survey_id == survey_id,
                SurveyResponse.respondent_user_id == current_user.user_id,
            )
        )
    ).scalar_one_or_none()
    if existing:
        existing.answers_json = payload.answers
        existing.submitted_at = utcnow()
    else:
        db.add(
            SurveyResponse(
                survey_id=survey_id,
                respondent_user_id=current_user.user_id,
                answers_json=payload.answers,
            )
        )
    await db.commit()
    return {"status": "submitted"}


@router.get("/surveys/{survey_id}/analytics")
async def get_survey_analytics(
    survey_id: uuid.UUID,
    _: CurrentUserContext = Depends(require_permissions("surveys:read")),
    db: AsyncSession = Depends(get_db),
):
    s = await db.get(Survey, survey_id)
    if not s:
        raise HTTPException(status_code=404, detail="Khảo sát không tồn tại.")
    responses = (
        await db.execute(select(SurveyResponse).where(SurveyResponse.survey_id == survey_id))
    ).scalars().all()
    total = len(responses)

    question_stats = []
    for q in s.questions_json:
        qid = str(q.get("id"))
        counts: dict[str, int] = {str(opt): 0 for opt in q.get("options", [])}
        for r in responses:
            ans = str(r.answers_json.get(qid, ""))
            if ans:
                counts[ans] = counts.get(ans, 0) + 1
        question_stats.append(
            {
                "question_id": qid,
                "prompt": q.get("prompt"),
                "options": [
                    {
                        "option": opt,
                        "count": cnt,
                        "percent": round((cnt / total) * 100, 1) if total else 0.0,
                    }
                    for opt, cnt in counts.items()
                ],
            }
        )

    return {"survey_id": str(s.id), "title": s.title, "total_responses": total, "questions": question_stats}
