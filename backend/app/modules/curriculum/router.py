from typing import Any
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUserContext, require_permissions
from app.db.base import utcnow
from app.db.session import get_db
from app.modules.curriculum.models import (
    Activity,
    KnowledgeComponent,
    LessonKCMap,
    LessonPlan,
    Subject,
    Textbook,
    TextbookLesson,
)
from app.modules.iam.models import StaffProfile

router = APIRouter(prefix="/api/v1", tags=["Mod 6 & 26: Khung SGK, Bài tập & Giáo án"])


class ActivityCreate(BaseModel):
    kc_id: uuid.UUID
    textbook_lesson_id: uuid.UUID | None = None
    title: str = Field(..., min_length=2, max_length=255)
    template_type: str = Field(
        ...,
        pattern=r"^(multiple_choice|math_step_solver|drag_drop_classify|fill_blank_sequence|camera_hand_count|camera_air_draw|reading_aloud|notebook_snapshot)$",
    )
    difficulty_level: int = Field(default=1, ge=1, le=5)
    payload_json: dict[str, Any]
    status: str = Field(default="published", pattern=r"^(draft|pending_review|published)$")


class LessonPlanCreate(BaseModel):
    textbook_lesson_id: uuid.UUID | None = None
    title: str = Field(..., min_length=2, max_length=255)
    cv2345_sections_json: dict[str, Any]
    shared_in_school: bool = False


class LessonPlanReviewRequest(BaseModel):
    decision: str = Field(..., pattern=r"^(approved|changes_requested)$")
    review_notes: str | None = None


@router.get("/curriculum/subjects")
async def list_subjects(
    _: CurrentUserContext = Depends(require_permissions("curriculum:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(Subject).order_by(Subject.code))).scalars().all()
    return [
        {
            "id": str(s.id),
            "code": s.code,
            "name": s.name,
            "is_graded_with_score": s.is_graded_with_score,
        }
        for s in rows
    ]


@router.get("/curriculum/tree")
async def get_curriculum_tree(
    book: str = Query(default="kntt", pattern=r"^(kntt|canh_dieu|chan_troi)$"),
    grade: int = Query(default=3, ge=1, le=5),
    _: CurrentUserContext = Depends(require_permissions("curriculum:read")),
    db: AsyncSession = Depends(get_db),
):
    textbooks = (
        await db.execute(
            select(Textbook, Subject)
            .join(Subject, Subject.id == Textbook.subject_id)
            .where(Textbook.code == book, Textbook.grade_level == grade)
            .order_by(Subject.name)
        )
    ).all()

    kcs = (
        await db.execute(
            select(KnowledgeComponent)
            .where(KnowledgeComponent.grade_level == grade)
            .order_by(KnowledgeComponent.code)
        )
    ).scalars().all()
    kc_by_id = {kc.id: kc for kc in kcs}

    tree: list[dict[str, Any]] = []
    for tb, subj in textbooks:
        lessons = (
            await db.execute(
                select(TextbookLesson)
                .where(TextbookLesson.textbook_id == tb.id)
                .order_by(TextbookLesson.unit_number, TextbookLesson.lesson_number)
            )
        ).scalars().all()
        lesson_ids = [l.id for l in lessons]

        maps = (
            await db.execute(
                select(LessonKCMap).where(LessonKCMap.textbook_lesson_id.in_(lesson_ids))
            )
        ).scalars().all() if lesson_ids else []
        kc_ids_by_lesson: dict[uuid.UUID, list[uuid.UUID]] = {}
        for m in maps:
            kc_ids_by_lesson.setdefault(m.textbook_lesson_id, []).append(m.kc_id)

        acts = (
            await db.execute(
                select(Activity).where(
                    Activity.textbook_lesson_id.in_(lesson_ids),
                    Activity.deleted_at.is_(None),
                )
            )
        ).scalars().all() if lesson_ids else []
        acts_by_lesson: dict[uuid.UUID, list[Activity]] = {}
        for a in acts:
            if a.textbook_lesson_id:
                acts_by_lesson.setdefault(a.textbook_lesson_id, []).append(a)

        tree.append(
            {
                "textbook_id": str(tb.id),
                "book_code": tb.code,
                "title": tb.title,
                "publisher": tb.publisher,
                "grade_level": tb.grade_level,
                "subject": {"id": str(subj.id), "code": subj.code, "name": subj.name},
                "lessons": [
                    {
                        "id": str(l.id),
                        "unit_number": l.unit_number,
                        "lesson_number": l.lesson_number,
                        "title": l.title,
                        "objectives_summary": l.objectives_summary,
                        "kcs": [
                            {"id": str(kc_by_id[kid].id), "code": kc_by_id[kid].code, "title": kc_by_id[kid].title}
                            for kid in kc_ids_by_lesson.get(l.id, [])
                            if kid in kc_by_id
                        ],
                        "activities_count": len(acts_by_lesson.get(l.id, [])),
                    }
                    for l in lessons
                ],
            }
        )

    return {
        "book": book,
        "grade": grade,
        "textbooks": tree,
        "knowledge_components": [
            {
                "id": str(kc.id),
                "subject_id": str(kc.subject_id),
                "code": kc.code,
                "title": kc.title,
                "description": kc.description,
            }
            for kc in kcs
        ],
    }


@router.get("/knowledge-components")
async def list_kcs(
    grade_level: int | None = None,
    subject_id: uuid.UUID | None = None,
    _: CurrentUserContext = Depends(require_permissions("curriculum:read")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(KnowledgeComponent).order_by(KnowledgeComponent.grade_level, KnowledgeComponent.code)
    if grade_level:
        stmt = stmt.where(KnowledgeComponent.grade_level == grade_level)
    if subject_id:
        stmt = stmt.where(KnowledgeComponent.subject_id == subject_id)
    rows = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(k.id),
            "subject_id": str(k.subject_id),
            "grade_level": k.grade_level,
            "code": k.code,
            "title": k.title,
            "description": k.description,
        }
        for k in rows
    ]


@router.get("/activities")
async def list_activities(
    template_type: str | None = None,
    kc_id: uuid.UUID | None = None,
    lesson_id: uuid.UUID | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    _: CurrentUserContext = Depends(require_permissions("curriculum:read")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Activity).where(Activity.deleted_at.is_(None)).order_by(Activity.created_at.desc())
    if template_type:
        stmt = stmt.where(Activity.template_type == template_type)
    if kc_id:
        stmt = stmt.where(Activity.kc_id == kc_id)
    if lesson_id:
        stmt = stmt.where(Activity.textbook_lesson_id == lesson_id)
    if status_filter:
        stmt = stmt.where(Activity.status == status_filter)
    rows = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(a.id),
            "kc_id": str(a.kc_id),
            "textbook_lesson_id": str(a.textbook_lesson_id) if a.textbook_lesson_id else None,
            "title": a.title,
            "template_type": a.template_type,
            "difficulty_level": a.difficulty_level,
            "payload_json": a.payload_json,
            "status": a.status,
            "created_by_ai": a.created_by_ai,
        }
        for a in rows
    ]


@router.get("/activities/{activity_id}")
async def get_activity(
    activity_id: uuid.UUID,
    _: CurrentUserContext = Depends(require_permissions("curriculum:read")),
    db: AsyncSession = Depends(get_db),
):
    act = (
        await db.execute(select(Activity).where(Activity.id == activity_id, Activity.deleted_at.is_(None)))
    ).scalar_one_or_none()
    if not act:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài tập.")
    return {
        "id": str(act.id),
        "kc_id": str(act.kc_id),
        "textbook_lesson_id": str(act.textbook_lesson_id) if act.textbook_lesson_id else None,
        "title": act.title,
        "template_type": act.template_type,
        "difficulty_level": act.difficulty_level,
        "payload_json": act.payload_json,
        "status": act.status,
        "created_by_ai": act.created_by_ai,
    }


@router.post("/activities", status_code=status.HTTP_201_CREATED)
async def create_activity(
    payload: ActivityCreate,
    actor: CurrentUserContext = Depends(require_permissions("curriculum:write")),
    db: AsyncSession = Depends(get_db),
):
    act = Activity(**payload.model_dump(), created_by=actor.user_id)
    db.add(act)
    await db.commit()
    await db.refresh(act)
    return {"id": str(act.id), "title": act.title, "template_type": act.template_type, "status": act.status}


@router.patch("/activities/{activity_id}/publish")
async def publish_activity(
    activity_id: uuid.UUID,
    _: CurrentUserContext = Depends(require_permissions("curriculum:write")),
    db: AsyncSession = Depends(get_db),
):
    act = await db.get(Activity, activity_id)
    if not act or act.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài tập.")
    act.status = "published"
    await db.commit()
    return {"id": str(act.id), "status": act.status}


# ---------------------------------------------------------------------------
# Module 26: Giáo án Công văn 2345 & Luồng duyệt Tổ trưởng
# ---------------------------------------------------------------------------
@router.get("/lesson-plans")
async def list_lesson_plans(
    review_status: str | None = None,
    current_user: CurrentUserContext = Depends(require_permissions("lesson_plans:read")),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(LessonPlan, StaffProfile)
        .join(StaffProfile, StaffProfile.id == LessonPlan.teacher_id)
        .where(LessonPlan.deleted_at.is_(None))
        .order_by(LessonPlan.updated_at.desc())
    )
    if review_status:
        stmt = stmt.where(LessonPlan.review_status == review_status)
    if not current_user.has_any_role("admin_bgh", "head_of_dept") and current_user.staff_id:
        stmt = stmt.where(
            (LessonPlan.teacher_id == current_user.staff_id) | (LessonPlan.shared_in_school.is_(True))
        )

    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": str(lp.id),
            "teacher_id": str(lp.teacher_id),
            "teacher_name": sp.full_name,
            "textbook_lesson_id": str(lp.textbook_lesson_id) if lp.textbook_lesson_id else None,
            "title": lp.title,
            "cv2345_sections_json": lp.cv2345_sections_json,
            "ai_generated": lp.ai_generated,
            "review_status": lp.review_status,
            "review_notes": lp.review_notes,
            "shared_in_school": lp.shared_in_school,
            "updated_at": lp.updated_at,
        }
        for lp, sp in rows
    ]


@router.post("/lesson-plans", status_code=status.HTTP_201_CREATED)
async def create_lesson_plan(
    payload: LessonPlanCreate,
    actor: CurrentUserContext = Depends(require_permissions("lesson_plans:write")),
    db: AsyncSession = Depends(get_db),
):
    if not actor.staff_id:
        raise HTTPException(status_code=403, detail="Chỉ tài khoản Giáo viên mới soạn được giáo án.")
    lp = LessonPlan(
        teacher_id=actor.staff_id,
        textbook_lesson_id=payload.textbook_lesson_id,
        title=payload.title,
        cv2345_sections_json=payload.cv2345_sections_json,
        shared_in_school=payload.shared_in_school,
        review_status="draft",
    )
    db.add(lp)
    await db.commit()
    await db.refresh(lp)
    return {"id": str(lp.id), "title": lp.title, "review_status": lp.review_status}


@router.post("/lesson-plans/{plan_id}/submit-review")
async def submit_lesson_plan_review(
    plan_id: uuid.UUID,
    actor: CurrentUserContext = Depends(require_permissions("lesson_plans:write")),
    db: AsyncSession = Depends(get_db),
):
    lp = await db.get(LessonPlan, plan_id)
    if not lp or lp.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Không tìm thấy giáo án.")
    if actor.staff_id and lp.teacher_id != actor.staff_id and not actor.has_any_role("admin_bgh"):
        raise HTTPException(status_code=403, detail="Bạn chỉ có thể trình ký giáo án của mình.")
    lp.review_status = "pending_review"
    await db.commit()
    return {"id": str(lp.id), "review_status": lp.review_status}


@router.post("/lesson-plans/{plan_id}/review")
async def review_lesson_plan(
    plan_id: uuid.UUID,
    payload: LessonPlanReviewRequest,
    actor: CurrentUserContext = Depends(require_permissions("lesson_plans:review")),
    db: AsyncSession = Depends(get_db),
):
    lp = await db.get(LessonPlan, plan_id)
    if not lp or lp.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Không tìm thấy giáo án.")
    lp.review_status = payload.decision
    lp.review_notes = payload.review_notes
    lp.reviewer_id = actor.staff_id
    if payload.decision == "approved":
        lp.shared_in_school = True
    await db.commit()
    return {"id": str(lp.id), "review_status": lp.review_status, "review_notes": lp.review_notes}
