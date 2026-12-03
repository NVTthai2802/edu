from datetime import date
import io
import os
from pathlib import Path
from typing import Any
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
import openpyxl
from pydantic import BaseModel, Field
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import log_audit_event
from app.core.config import get_settings
from app.core.rbac import (
    CurrentUserContext,
    assert_class_access,
    assert_student_access,
    get_current_user,
    require_permissions,
)
from app.db.base import utcnow
from app.db.session import get_db
from app.modules.ai.adaptive.bkt_engine import (
    compute_next_review,
    compute_tt27_level,
    generate_30s_parent_digest,
    generate_tt27_comment,
    update_bkt_mastery,
)
from app.modules.attendance_behavior.models import AttendanceRecord, BehaviorRecord
from app.modules.communication.notifications_router import (
    dispatch_notification,
    get_parent_user_ids_for_student,
)
from app.modules.curriculum.models import Activity, KnowledgeComponent, Subject
from app.modules.iam.models import Student
from app.modules.learning.models import (
    Assignment,
    Attempt,
    GradingScheme,
    PeriodicAssessment,
    StudentMastery,
    StudyPlan,
    StudyPlanItem,
)
from app.modules.organization.models import AcademicYear, ClassEnrollment, SchoolClass

router = APIRouter(prefix="/api/v1", tags=["Mod 6, 23, 24: LMS, Sổ điểm TT27 & Báo cáo"])


class AssignmentCreate(BaseModel):
    class_id: uuid.UUID
    title: str = Field(..., min_length=2, max_length=255)
    description: str | None = None
    activity_ids: list[uuid.UUID]


class AttemptCreate(BaseModel):
    student_id: uuid.UUID | None = None
    activity_id: uuid.UUID
    assignment_id: uuid.UUID | None = None
    score: float = Field(..., ge=0)
    max_score: float = Field(default=100.0, gt=0)
    response_time_ms: int = Field(default=0, ge=0)
    hints_used: int = Field(default=0, ge=0)
    error_code: str | None = None
    input_mode: str = Field(
        default="touch",
        pattern=r"^(touch|camera_hand|camera_airdraw|camera_snapshot|voice)$",
    )
    detail_json: dict[str, Any] | None = None


class BatchApproveStudyPlansRequest(BaseModel):
    study_plan_ids: list[uuid.UUID]
    send_notifications: bool = True


class TT27GradeEntry(BaseModel):
    student_id: uuid.UUID
    level: str = Field(..., pattern=r"^(T|H|C)$")
    exam_score: float | None = Field(default=None, ge=0, le=10)
    teacher_comment: str | None = None


class TT27BatchPutRequest(BaseModel):
    class_id: uuid.UUID
    subject_id: uuid.UUID
    academic_year_id: uuid.UUID
    term_code: str = Field(..., pattern=r"^(mid_1|end_1|mid_2|end_2)$")
    entries: list[TT27GradeEntry]
    lock_grades: bool = False


def _register_unicode_font() -> str:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            if "DejaVuSans" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("DejaVuSans", path))
            return "DejaVuSans"
    return "Helvetica"


# ---------------------------------------------------------------------------
# Assignments & Student Attempts (Real-time BKT Mastery Update)
# ---------------------------------------------------------------------------
@router.get("/assignments")
async def list_assignments(
    class_id: uuid.UUID | None = None,
    current_user: CurrentUserContext = Depends(require_permissions("curriculum:read")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Assignment).order_by(Assignment.created_at.desc())
    if class_id:
        await assert_class_access(db, current_user, class_id)
        stmt = stmt.where(Assignment.class_id == class_id)
    elif current_user.student_id or current_user.kid_mode_student_id:
        sid = current_user.kid_mode_student_id or current_user.student_id
        cids = (
            await db.execute(
                select(ClassEnrollment.class_id).where(
                    ClassEnrollment.student_id == sid, ClassEnrollment.status == "active"
                )
            )
        ).scalars().all()
        if not cids:
            return []
        stmt = stmt.where(Assignment.class_id.in_(list(cids)))

    rows = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(a.id),
            "class_id": str(a.class_id),
            "title": a.title,
            "description": a.description,
            "activity_ids": a.activity_ids_json,
            "status": a.status,
            "created_at": a.created_at,
        }
        for a in rows
    ]


@router.post("/assignments", status_code=status.HTTP_201_CREATED)
async def create_assignment(
    payload: AssignmentCreate,
    actor: CurrentUserContext = Depends(require_permissions("curriculum:write")),
    db: AsyncSession = Depends(get_db),
):
    await assert_class_access(db, actor, payload.class_id)
    if not actor.staff_id:
        raise HTTPException(status_code=403, detail="Chỉ giáo viên mới giao bài tập.")
    a = Assignment(
        class_id=payload.class_id,
        teacher_id=actor.staff_id,
        title=payload.title,
        description=payload.description,
        activity_ids_json=[str(x) for x in payload.activity_ids],
    )
    db.add(a)
    await db.commit()
    await db.refresh(a)
    return {"id": str(a.id), "title": a.title}


@router.post("/attempts", status_code=status.HTTP_201_CREATED)
async def submit_attempt(
    payload: AttemptCreate,
    current_user: CurrentUserContext = Depends(require_permissions("learning:play")),
    db: AsyncSession = Depends(get_db),
):
    target_student_id = payload.student_id or current_user.kid_mode_student_id or current_user.student_id
    if not target_student_id:
        raise HTTPException(status_code=400, detail="Không xác định được học sinh làm bài.")
    await assert_student_access(db, current_user, target_student_id)

    activity = await db.get(Activity, payload.activity_id)
    if not activity or activity.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Bài tập không tồn tại.")

    attempt = Attempt(
        student_id=target_student_id,
        activity_id=payload.activity_id,
        assignment_id=payload.assignment_id,
        score=payload.score,
        max_score=payload.max_score,
        response_time_ms=payload.response_time_ms,
        hints_used=payload.hints_used,
        error_code=payload.error_code,
        input_mode=payload.input_mode,
        detail_json=payload.detail_json,
    )
    db.add(attempt)

    # Real-time BKT update on StudentMastery
    is_correct = (payload.score / payload.max_score) >= 0.70
    mastery = (
        await db.execute(
            select(StudentMastery).where(
                StudentMastery.student_id == target_student_id,
                StudentMastery.kc_id == activity.kc_id,
            )
        )
    ).scalar_one_or_none()
    if mastery is None:
        mastery = StudentMastery(
            student_id=target_student_id,
            kc_id=activity.kc_id,
            p_mastery=0.35,
            attempts_count=0,
            consecutive_correct=0,
            top_error_codes_json={},
            tt27_level="H",
        )
        db.add(mastery)

    new_p = update_bkt_mastery(
        mastery.p_mastery, is_correct=is_correct, hints_used=payload.hints_used
    )
    mastery.p_mastery = new_p
    mastery.attempts_count += 1
    mastery.consecutive_correct = (mastery.consecutive_correct + 1) if is_correct else 0
    mastery.tt27_level = compute_tt27_level(new_p)
    mastery.next_review_at = compute_next_review(new_p, mastery.consecutive_correct)

    if payload.error_code and payload.error_code != "correct":
        err_map = dict(mastery.top_error_codes_json or {})
        err_map[payload.error_code] = int(err_map.get(payload.error_code, 0)) + 1
        mastery.top_error_codes_json = err_map

    await db.commit()
    await db.refresh(attempt)
    return {
        "attempt_id": str(attempt.id),
        "kc_id": str(activity.kc_id),
        "p_mastery": mastery.p_mastery,
        "mastery_percent": round(mastery.p_mastery * 100),
        "tt27_level": mastery.tt27_level,
        "next_review_at": mastery.next_review_at,
    }


@router.get("/students/{student_id}/mastery")
async def get_student_mastery(
    student_id: uuid.UUID,
    current_user: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await assert_student_access(db, current_user, student_id)
    rows = (
        await db.execute(
            select(StudentMastery, KnowledgeComponent)
            .join(KnowledgeComponent, KnowledgeComponent.id == StudentMastery.kc_id)
            .where(StudentMastery.student_id == student_id)
            .order_by(StudentMastery.p_mastery.asc())
        )
    ).all()
    return [
        {
            "kc_id": str(kc.id),
            "kc_code": kc.code,
            "kc_title": kc.title,
            "p_mastery": m.p_mastery,
            "mastery_percent": round(m.p_mastery * 100),
            "attempts_count": m.attempts_count,
            "tt27_level": m.tt27_level,
            "top_error_codes": m.top_error_codes_json,
        }
        for m, kc in rows
    ]


# ---------------------------------------------------------------------------
# BKT Personalized Study Plans & Batch Approval
# ---------------------------------------------------------------------------
@router.get("/study-plans")
async def list_study_plans(
    class_id: uuid.UUID | None = None,
    student_id: uuid.UUID | None = None,
    current_user: CurrentUserContext = Depends(require_permissions("study_plans:read")),
    db: AsyncSession = Depends(get_db),
):
    if class_id:
        await assert_class_access(db, current_user, class_id)
    if student_id:
        await assert_student_access(db, current_user, student_id)

    stmt = (
        select(StudyPlan, Student)
        .join(Student, Student.id == StudyPlan.student_id)
        .order_by(StudyPlan.week_start_date.desc(), Student.full_name)
    )
    if class_id:
        stmt = stmt.where(StudyPlan.class_id == class_id)
    if student_id:
        stmt = stmt.where(StudyPlan.student_id == student_id)
    if current_user.student_id or current_user.kid_mode_student_id:
        stmt = stmt.where(
            StudyPlan.student_id == (current_user.kid_mode_student_id or current_user.student_id),
            StudyPlan.status.in_(["approved", "sent"]),
        )

    plans = (await db.execute(stmt)).all()
    plan_ids = [p.id for p, _ in plans]
    items_by_plan: dict[uuid.UUID, list[dict[str, Any]]] = {}
    if plan_ids:
        item_rows = (
            await db.execute(
                select(StudyPlanItem, Activity, KnowledgeComponent)
                .join(Activity, Activity.id == StudyPlanItem.activity_id)
                .join(KnowledgeComponent, KnowledgeComponent.id == StudyPlanItem.kc_id)
                .where(StudyPlanItem.study_plan_id.in_(plan_ids))
            )
        ).all()
        for spi, act, kc in item_rows:
            items_by_plan.setdefault(spi.study_plan_id, []).append(
                {
                    "id": str(spi.id),
                    "activity_id": str(act.id),
                    "activity_title": act.title,
                    "template_type": act.template_type,
                    "kc_title": kc.title,
                    "reason": spi.reason,
                    "completed_at": spi.completed_at,
                }
            )

    return [
        {
            "id": str(p.id),
            "student_id": str(p.student_id),
            "student_name": st.full_name,
            "class_id": str(p.class_id),
            "week_start_date": p.week_start_date,
            "ability_cluster": p.ability_cluster,
            "status": p.status,
            "parent_digest_text": p.parent_digest_text,
            "items": items_by_plan.get(p.id, []),
        }
        for p, st in plans
    ]


@router.post("/study-plans/batch-approve")
async def batch_approve_study_plans(
    payload: BatchApproveStudyPlansRequest,
    actor: CurrentUserContext = Depends(require_permissions("study_plans:approve")),
    db: AsyncSession = Depends(get_db),
):
    plans = (
        await db.execute(select(StudyPlan).where(StudyPlan.id.in_(payload.study_plan_ids)))
    ).scalars().all()
    approved_count = 0
    for p in plans:
        p.status = "sent" if payload.send_notifications else "approved"
        p.approved_by_teacher_id = actor.staff_id
        p.approved_at = utcnow()
        approved_count += 1
        if payload.send_notifications:
            parent_uids = await get_parent_user_ids_for_student(db, p.student_id)
            if parent_uids:
                await dispatch_notification(
                    db,
                    title="Kế hoạch học tập tuần mới của con",
                    body=p.parent_digest_text,
                    category="study_plan",
                    recipient_user_ids=parent_uids,
                    sender_user_id=actor.user_id,
                    action_url="/parent/progress",
                )
    await db.commit()
    return {"approved_count": approved_count}


# ---------------------------------------------------------------------------
# Module 23: Sổ theo dõi đánh giá Thông tư 27 (MOET)
# ---------------------------------------------------------------------------
@router.get("/grades/tt27")
async def get_tt27_grades(
    class_id: uuid.UUID,
    subject_id: uuid.UUID,
    academic_year_id: uuid.UUID,
    term_code: str = Query(default="mid_1", pattern=r"^(mid_1|end_1|mid_2|end_2)$"),
    current_user: CurrentUserContext = Depends(require_permissions("grades:read")),
    db: AsyncSession = Depends(get_db),
):
    await assert_class_access(db, current_user, class_id)
    subj = await db.get(Subject, subject_id)

    students = (
        await db.execute(
            select(Student)
            .join(ClassEnrollment, ClassEnrollment.student_id == Student.id)
            .where(
                ClassEnrollment.class_id == class_id,
                ClassEnrollment.status == "active",
                Student.deleted_at.is_(None),
            )
            .order_by(Student.full_name)
        )
    ).scalars().all()

    sids = [s.id for s in students]
    existing_rows = (
        await db.execute(
            select(PeriodicAssessment).where(
                PeriodicAssessment.student_id.in_(sids),
                PeriodicAssessment.subject_id == subject_id,
                PeriodicAssessment.academic_year_id == academic_year_id,
                PeriodicAssessment.term_code == term_code,
            )
        )
    ).scalars().all() if sids else []
    by_student = {r.student_id: r for r in existing_rows}

    # Fetch BKT mastery per student for AI draft suggestion
    mastery_rows = (
        await db.execute(
            select(StudentMastery.student_id, func.avg(StudentMastery.p_mastery))
            .where(StudentMastery.student_id.in_(sids))
            .group_by(StudentMastery.student_id)
        )
    ).all() if sids else []
    avg_mastery_map = {sid: float(avg_m) for sid, avg_m in mastery_rows}

    result = []
    for st in students:
        pa = by_student.get(st.id)
        suggested_level = compute_tt27_level(avg_mastery_map.get(st.id, 0.65))
        ai_draft = (
            pa.ai_draft_comment
            if pa and pa.ai_draft_comment
            else generate_tt27_comment(
                student_name=st.full_name,
                subject_name=subj.name if subj else "Môn học",
                level=pa.level if pa else suggested_level,
            )
        )
        result.append(
            {
                "student_id": str(st.id),
                "student_code": st.student_code,
                "student_name": st.full_name,
                "level": pa.level if pa else suggested_level,
                "exam_score": pa.exam_score if pa else None,
                "teacher_comment": pa.teacher_comment if pa else ai_draft,
                "ai_draft_comment": ai_draft,
                "locked": bool(pa and pa.locked_at is not None),
            }
        )
    return result


@router.put("/grades/tt27/batch")
async def put_tt27_grades_batch(
    payload: TT27BatchPutRequest,
    actor: CurrentUserContext = Depends(require_permissions("grades:write")),
    db: AsyncSession = Depends(get_db),
):
    await assert_class_access(db, actor, payload.class_id)
    scheme = (
        await db.execute(select(GradingScheme).where(GradingScheme.code == "MOET_TT27"))
    ).scalar_one_or_none()
    if scheme is None:
        scheme = GradingScheme(
            code="MOET_TT27",
            name="Thông tư 27/2020/TT-BGDĐT",
            config_json={"levels": ["T", "H", "C"]},
        )
        db.add(scheme)
        await db.flush()

    subj = await db.get(Subject, payload.subject_id)
    saved = 0
    for entry in payload.entries:
        existing = (
            await db.execute(
                select(PeriodicAssessment).where(
                    PeriodicAssessment.student_id == entry.student_id,
                    PeriodicAssessment.subject_id == payload.subject_id,
                    PeriodicAssessment.academic_year_id == payload.academic_year_id,
                    PeriodicAssessment.term_code == payload.term_code,
                )
            )
        ).scalar_one_or_none()
        if existing and existing.locked_at is not None and not actor.has_permission("grades:lock"):
            raise HTTPException(status_code=403, detail="Sổ điểm đã bị khóa bởi Giáo vụ/BGH.")

        st = await db.get(Student, entry.student_id)
        draft = generate_tt27_comment(
            student_name=st.full_name if st else "Học sinh",
            subject_name=subj.name if subj else "Môn học",
            level=entry.level,
        )
        if existing:
            before = {"level": existing.level, "exam_score": existing.exam_score}
            existing.level = entry.level
            existing.exam_score = entry.exam_score
            existing.teacher_comment = entry.teacher_comment or existing.teacher_comment or draft
            existing.ai_draft_comment = draft
            if payload.lock_grades and actor.has_permission("grades:lock"):
                existing.locked_at = utcnow()
            await log_audit_event(
                db,
                actor_user_id=actor.user_id,
                actor_role=",".join(actor.roles),
                action="grades.tt27_update",
                entity_type="periodic_assessment",
                entity_id=existing.id,
                before_data=before,
                after_data={"level": entry.level, "exam_score": entry.exam_score},
            )
        else:
            pa = PeriodicAssessment(
                student_id=entry.student_id,
                subject_id=payload.subject_id,
                academic_year_id=payload.academic_year_id,
                term_code=payload.term_code,
                scheme_id=scheme.id,
                level=entry.level,
                exam_score=entry.exam_score,
                teacher_comment=entry.teacher_comment or draft,
                ai_draft_comment=draft,
                locked_at=utcnow() if (payload.lock_grades and actor.has_permission("grades:lock")) else None,
                created_by=actor.user_id,
            )
            db.add(pa)
            await db.flush()
            await log_audit_event(
                db,
                actor_user_id=actor.user_id,
                actor_role=",".join(actor.roles),
                action="grades.tt27_create",
                entity_type="periodic_assessment",
                entity_id=pa.id,
                after_data={"level": entry.level, "exam_score": entry.exam_score},
            )
        saved += 1

    await db.commit()
    return {"saved": saved}


# ---------------------------------------------------------------------------
# Module 24: Parent 30s Digest, Early Warning Dashboard, PDF/Excel Exports
# ---------------------------------------------------------------------------
@router.get("/reports/student/{student_id}/parent-digest")
async def get_student_parent_digest(
    student_id: uuid.UUID,
    current_user: CurrentUserContext = Depends(require_permissions("reports:read")),
    db: AsyncSession = Depends(get_db),
):
    await assert_student_access(db, current_user, student_id)
    student = await db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy học sinh.")

    mastery_rows = (
        await db.execute(
            select(StudentMastery, KnowledgeComponent)
            .join(KnowledgeComponent, KnowledgeComponent.id == StudentMastery.kc_id)
            .where(StudentMastery.student_id == student_id)
            .order_by(StudentMastery.p_mastery.desc())
        )
    ).all()
    stars_total = (
        await db.execute(
            select(func.coalesce(func.sum(BehaviorRecord.points), 0)).where(
                BehaviorRecord.student_id == student_id
            )
        )
    ).scalar_one()

    mastered = [kc.title for m, kc in mastery_rows if m.p_mastery >= 0.75]
    focus = [kc.title for m, kc in reversed(mastery_rows) if m.p_mastery < 0.65]
    avg_m = (
        sum(m.p_mastery for m, _ in mastery_rows) / len(mastery_rows) if mastery_rows else 0.65
    )
    cluster = "Vượt chuẩn" if avg_m >= 0.82 else ("Vững cơ bản" if avg_m >= 0.65 else "Cần củng cố kỹ năng")

    digest_text = generate_30s_parent_digest(
        student_name=student.full_name,
        cluster=cluster,
        mastered_titles=mastered,
        focus_titles=focus,
        stars_count=int(stars_total),
    )
    latest_plan = (
        await db.execute(
            select(StudyPlan)
            .where(StudyPlan.student_id == student_id, StudyPlan.status.in_(["approved", "sent"]))
            .order_by(StudyPlan.week_start_date.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    grades = (
        await db.execute(
            select(PeriodicAssessment, Subject)
            .join(Subject, Subject.id == PeriodicAssessment.subject_id)
            .where(PeriodicAssessment.student_id == student_id)
        )
    ).all()

    return {
        "student_id": str(student.id),
        "student_name": student.full_name,
        "stars_total": int(stars_total),
        "avg_mastery_percent": round(avg_m * 100),
        "ability_cluster": cluster,
        "digest_text": latest_plan.parent_digest_text if latest_plan else digest_text,
        "grades": [
            {
                "subject": subj.name,
                "term_code": pa.term_code,
                "level": pa.level,
                "exam_score": pa.exam_score,
                "teacher_comment": pa.teacher_comment,
            }
            for pa, subj in grades
        ],
    }


@router.get("/reports/school/early-warning")
async def school_early_warning(
    _: CurrentUserContext = Depends(require_permissions("reports:read")),
    db: AsyncSession = Depends(get_db),
):
    students = (
        await db.execute(select(Student).where(Student.deleted_at.is_(None), Student.status == "active"))
    ).scalars().all()
    warnings: list[dict[str, Any]] = []

    for st in students:
        unexcused = (
            await db.execute(
                select(func.count(AttendanceRecord.id)).where(
                    AttendanceRecord.student_id == st.id,
                    AttendanceRecord.status == "absent_unexcused",
                )
            )
        ).scalar_one()
        low_mastery_count = (
            await db.execute(
                select(func.count(StudentMastery.id)).where(
                    StudentMastery.student_id == st.id,
                    StudentMastery.p_mastery < 0.50,
                )
            )
        ).scalar_one()
        if unexcused >= 2 or low_mastery_count >= 1:
            warnings.append(
                {
                    "student_id": str(st.id),
                    "student_code": st.student_code,
                    "student_name": st.full_name,
                    "unexcused_absences": int(unexcused),
                    "low_mastery_kcs": int(low_mastery_count),
                    "risk_level": "high" if (unexcused >= 3 or low_mastery_count >= 2) else "medium",
                }
            )

    return {
        "total_active_students": len(students),
        "flagged_count": len(warnings),
        "flagged_students": warnings,
    }


@router.get("/reports/export/pdf")
async def export_tt27_pdf(
    class_id: uuid.UUID,
    _: CurrentUserContext = Depends(require_permissions("reports:export")),
    db: AsyncSession = Depends(get_db),
):
    cls = await db.get(SchoolClass, class_id)
    if not cls:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp học.")

    students = (
        await db.execute(
            select(Student)
            .join(ClassEnrollment, ClassEnrollment.student_id == Student.id)
            .where(ClassEnrollment.class_id == class_id, ClassEnrollment.status == "active")
            .order_by(Student.full_name)
        )
    ).scalars().all()

    font_name = _register_unicode_font()
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    y = height - 50
    c.setFont(font_name, 14)
    c.drawString(48, y, f"BÁO CÁO HỌC TẬP THÔNG TƯ 27 — LỚP {cls.name}")
    y -= 24
    c.setFont(font_name, 10)
    c.drawString(48, y, f"Ngày xuất: {date.today().strftime('%d/%m/%Y')} • Sĩ số: {len(students)} học sinh")
    y -= 28

    for idx, st in enumerate(students, start=1):
        if y < 60:
            c.showPage()
            c.setFont(font_name, 10)
            y = height - 50
        avg_m = (
            await db.execute(
                select(func.avg(StudentMastery.p_mastery)).where(StudentMastery.student_id == st.id)
            )
        ).scalar_one()
        pct = round(float(avg_m or 0.65) * 100)
        lvl = compute_tt27_level(float(avg_m or 0.65))
        c.drawString(48, y, f"{idx}. {st.student_code} - {st.full_name} | Thành thạo BKT: {pct}% | Mức TT27: {lvl}")
        y -= 18

    c.save()
    return Response(
        content=buf.getvalue(),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="hoc_ba_lop_{cls.name}.pdf"'},
    )


@router.get("/reports/export/excel")
async def export_tt27_excel(
    class_id: uuid.UUID,
    _: CurrentUserContext = Depends(require_permissions("reports:export")),
    db: AsyncSession = Depends(get_db),
):
    cls = await db.get(SchoolClass, class_id)
    if not cls:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp học.")

    students = (
        await db.execute(
            select(Student)
            .join(ClassEnrollment, ClassEnrollment.student_id == Student.id)
            .where(ClassEnrollment.class_id == class_id, ClassEnrollment.status == "active")
            .order_by(Student.full_name)
        )
    ).scalars().all()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f"Lop_{cls.name}"
    ws.append(["STT", "Mã HS", "Họ và tên", "Thành thạo BKT (%)", "Mức TT27 gợi ý"])
    for idx, st in enumerate(students, start=1):
        avg_m = (
            await db.execute(
                select(func.avg(StudentMastery.p_mastery)).where(StudentMastery.student_id == st.id)
            )
        ).scalar_one()
        pct = round(float(avg_m or 0.65) * 100)
        lvl = compute_tt27_level(float(avg_m or 0.65))
        ws.append([idx, st.student_code, st.full_name, pct, lvl])

    buf = io.BytesIO()
    wb.save(buf)
    return Response(
        content=buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="so_diem_tt27_{cls.name}.xlsx"'},
    )


@router.delete("/students/{student_id}/snapshots")
async def delete_student_snapshots(
    student_id: uuid.UUID,
    current_user: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Nghị định 13/2023/NĐ-CP: Parent can immediately wipe stored camera snapshots."""
    await assert_student_access(db, current_user, student_id)
    settings = get_settings()
    attempts = (
        await db.execute(
            select(Attempt).where(
                Attempt.student_id == student_id, Attempt.snapshot_storage_key.is_not(None)
            )
        )
    ).scalars().all()
    deleted_files = 0
    for att in attempts:
        if att.snapshot_storage_key:
            target = settings.storage_path / att.snapshot_storage_key
            if target.exists():
                target.unlink()
                deleted_files += 1
            att.snapshot_storage_key = None
            att.snapshot_expires_at = None
    await db.commit()
    return {"deleted_records": len(attempts), "deleted_files": deleted_files}
