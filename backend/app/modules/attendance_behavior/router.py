from datetime import date
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import log_audit_event
from app.core.rbac import (
    CurrentUserContext,
    assert_class_access,
    assert_student_access,
    get_current_user,
    require_permissions,
)
from app.core.security import hash_token_sha256
from app.db.session import get_db
from app.modules.attendance_behavior.models import AttendanceRecord, BehaviorRecord, LeaveRequest
from app.modules.communication.notifications_router import (
    dispatch_notification,
    get_parent_user_ids_for_student,
)
from app.modules.iam.models import Student
from app.modules.organization.models import ClassEnrollment

router = APIRouter(prefix="/api/v1", tags=["Mod 13 & 14: Điểm danh & Hạnh kiểm"])


class AttendanceEntry(BaseModel):
    student_id: uuid.UUID
    status: str = Field(..., pattern=r"^(present|absent_excused|absent_unexcused|late)$")
    meal_registered: bool = True
    note: str | None = None


class AttendanceBatchRequest(BaseModel):
    class_id: uuid.UUID
    attendance_date: date
    session: str = Field(default="morning", pattern=r"^(morning|boarding|afternoon)$")
    entries: list[AttendanceEntry]


class AttendanceQRScanRequest(BaseModel):
    class_id: uuid.UUID
    qr_token: str
    attendance_date: date | None = None
    session: str = Field(default="morning", pattern=r"^(morning|boarding|afternoon)$")


class LeaveRequestCreate(BaseModel):
    student_id: uuid.UUID
    from_date: date
    to_date: date
    reason: str = Field(..., min_length=3)


class BehaviorCreate(BaseModel):
    student_id: uuid.UUID
    class_id: uuid.UUID
    record_type: str = Field(default="star_reward", pattern=r"^(star_reward|good_child_badge|reminder)$")
    quality_tag: str = Field(
        default="cham_chi",
        pattern=r"^(yeu_nuoc|nhan_ai|cham_chi|trung_thuc|trach_nhiem)$",
    )
    points: int = Field(default=1, ge=-5, le=10)
    title: str = Field(..., min_length=2, max_length=200)
    note: str | None = None


@router.get("/attendance")
async def list_attendance(
    class_id: uuid.UUID | None = None,
    student_id: uuid.UUID | None = None,
    attendance_date: date | None = None,
    current_user: CurrentUserContext = Depends(require_permissions("attendance:read")),
    db: AsyncSession = Depends(get_db),
):
    if class_id:
        await assert_class_access(db, current_user, class_id)
    if student_id:
        await assert_student_access(db, current_user, student_id)

    stmt = (
        select(AttendanceRecord, Student)
        .join(Student, Student.id == AttendanceRecord.student_id)
        .order_by(AttendanceRecord.attendance_date.desc(), Student.full_name)
    )
    if class_id:
        stmt = stmt.where(AttendanceRecord.class_id == class_id)
    if student_id:
        stmt = stmt.where(AttendanceRecord.student_id == student_id)
    if attendance_date:
        stmt = stmt.where(AttendanceRecord.attendance_date == attendance_date)

    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": str(rec.id),
            "student_id": str(rec.student_id),
            "student_code": st.student_code,
            "student_name": st.full_name,
            "class_id": str(rec.class_id),
            "attendance_date": rec.attendance_date,
            "session": rec.session,
            "status": rec.status,
            "check_in_method": rec.check_in_method,
            "meal_registered": rec.meal_registered,
            "note": rec.note,
        }
        for rec, st in rows
    ]


@router.post("/attendance/batch")
async def batch_attendance(
    payload: AttendanceBatchRequest,
    actor: CurrentUserContext = Depends(require_permissions("attendance:write")),
    db: AsyncSession = Depends(get_db),
):
    await assert_class_access(db, actor, payload.class_id)
    updated_count = 0
    alerts_sent = 0

    for entry in payload.entries:
        existing = (
            await db.execute(
                select(AttendanceRecord).where(
                    AttendanceRecord.student_id == entry.student_id,
                    AttendanceRecord.attendance_date == payload.attendance_date,
                    AttendanceRecord.session == payload.session,
                )
            )
        ).scalar_one_or_none()
        if existing:
            existing.status = entry.status
            existing.meal_registered = (
                False if entry.status in {"absent_excused", "absent_unexcused"} else entry.meal_registered
            )
            existing.note = entry.note
            existing.marked_by_user_id = actor.user_id
        else:
            db.add(
                AttendanceRecord(
                    student_id=entry.student_id,
                    class_id=payload.class_id,
                    attendance_date=payload.attendance_date,
                    session=payload.session,
                    status=entry.status,
                    check_in_method="one_tap",
                    meal_registered=(
                        False
                        if entry.status in {"absent_excused", "absent_unexcused"}
                        else entry.meal_registered
                    ),
                    note=entry.note,
                    marked_by_user_id=actor.user_id,
                )
            )
        updated_count += 1

        # Automatic unexcused absence alert to parents!
        if entry.status == "absent_unexcused":
            st = await db.get(Student, entry.student_id)
            parent_uids = await get_parent_user_ids_for_student(db, entry.student_id)
            if parent_uids:
                await dispatch_notification(
                    db,
                    title=f"Cảnh báo vắng học không phép: {st.full_name if st else 'Học sinh'}",
                    body=(
                        f"Hôm nay ({payload.attendance_date.strftime('%d/%m/%Y')}), "
                        f"học sinh {st.full_name if st else ''} chưa có mặt tại lớp buổi {payload.session}. "
                        f"Phụ huynh vui lòng liên hệ GVCN hoặc gửi đơn xin nghỉ phép trên ứng dụng."
                    ),
                    category="attendance",
                    recipient_user_ids=parent_uids,
                    sender_user_id=actor.user_id,
                    action_url="/parent/attendance",
                )
                alerts_sent += 1

    await log_audit_event(
        db,
        actor_user_id=actor.user_id,
        actor_role=",".join(actor.roles),
        action="attendance.batch",
        entity_type="attendance",
        entity_id=payload.class_id,
        after_data={"date": str(payload.attendance_date), "count": updated_count, "alerts": alerts_sent},
    )
    await db.commit()
    return {"updated": updated_count, "absence_alerts_sent": alerts_sent}


@router.post("/attendance/qr-scan")
async def qr_scan_attendance(
    payload: AttendanceQRScanRequest,
    actor: CurrentUserContext = Depends(require_permissions("attendance:write")),
    db: AsyncSession = Depends(get_db),
):
    await assert_class_access(db, actor, payload.class_id)
    token_hash = hash_token_sha256(payload.qr_token.strip())
    student = (
        await db.execute(select(Student).where(Student.qr_login_token_hash == token_hash))
    ).scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Không nhận ra thẻ QR học sinh.")

    att_date = payload.attendance_date or date.today()
    existing = (
        await db.execute(
            select(AttendanceRecord).where(
                AttendanceRecord.student_id == student.id,
                AttendanceRecord.attendance_date == att_date,
                AttendanceRecord.session == payload.session,
            )
        )
    ).scalar_one_or_none()
    if existing:
        existing.status = "present"
        existing.check_in_method = "qr_scan"
        existing.meal_registered = student.boarding_enrolled
    else:
        db.add(
            AttendanceRecord(
                student_id=student.id,
                class_id=payload.class_id,
                attendance_date=att_date,
                session=payload.session,
                status="present",
                check_in_method="qr_scan",
                meal_registered=student.boarding_enrolled,
                marked_by_user_id=actor.user_id,
            )
        )
    await db.commit()
    return {
        "student_id": str(student.id),
        "student_code": student.student_code,
        "full_name": student.full_name,
        "status": "present",
    }


@router.get("/attendance/meal-headcount")
async def meal_headcount(
    target_date: date = Query(default_factory=date.today),
    _: CurrentUserContext = Depends(require_permissions("attendance:read")),
    db: AsyncSession = Depends(get_db),
):
    # Total boarding students vs attendance deductions
    total_boarding = (
        await db.execute(
            select(func.count(Student.id)).where(
                Student.deleted_at.is_(None),
                Student.status == "active",
                Student.boarding_enrolled.is_(True),
            )
        )
    ).scalar_one()

    absent_boarding = (
        await db.execute(
            select(func.count(AttendanceRecord.id))
            .join(Student, Student.id == AttendanceRecord.student_id)
            .where(
                AttendanceRecord.attendance_date == target_date,
                AttendanceRecord.session == "morning",
                Student.boarding_enrolled.is_(True),
                (
                    AttendanceRecord.status.in_(["absent_excused", "absent_unexcused"])
                    | AttendanceRecord.meal_registered.is_(False)
                ),
            )
        )
    ).scalar_one()

    checked_present = (
        await db.execute(
            select(func.count(AttendanceRecord.id)).where(
                AttendanceRecord.attendance_date == target_date,
                AttendanceRecord.session == "morning",
                AttendanceRecord.status.in_(["present", "late"]),
                AttendanceRecord.meal_registered.is_(True),
            )
        )
    ).scalar_one()

    return {
        "date": str(target_date),
        "total_boarding_enrolled": int(total_boarding),
        "absent_deductions": int(absent_boarding),
        "confirmed_meals_to_cook": max(0, int(total_boarding) - int(absent_boarding)),
        "checked_in_present": int(checked_present),
    }


@router.get("/leave-requests")
async def list_leave_requests(
    student_id: uuid.UUID | None = None,
    current_user: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(LeaveRequest, Student)
        .join(Student, Student.id == LeaveRequest.student_id)
        .order_by(LeaveRequest.created_at.desc())
    )
    if current_user.parent_id and not current_user.has_any_role("admin_bgh", "homeroom_teacher"):
        stmt = stmt.where(LeaveRequest.parent_id == current_user.parent_id)
    if student_id:
        await assert_student_access(db, current_user, student_id)
        stmt = stmt.where(LeaveRequest.student_id == student_id)
    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": str(lr.id),
            "student_id": str(lr.student_id),
            "student_name": st.full_name,
            "from_date": lr.from_date,
            "to_date": lr.to_date,
            "reason": lr.reason,
            "status": lr.status,
            "created_at": lr.created_at,
        }
        for lr, st in rows
    ]


@router.post("/leave-requests", status_code=status.HTTP_201_CREATED)
async def create_leave_request(
    payload: LeaveRequestCreate,
    current_user: CurrentUserContext = Depends(require_permissions("attendance:leave_request")),
    db: AsyncSession = Depends(get_db),
):
    await assert_student_access(db, current_user, payload.student_id)
    if not current_user.parent_id:
        raise HTTPException(status_code=403, detail="Chỉ phụ huynh mới gửi đơn xin nghỉ.")
    lr = LeaveRequest(
        student_id=payload.student_id,
        parent_id=current_user.parent_id,
        from_date=payload.from_date,
        to_date=payload.to_date,
        reason=payload.reason,
        status="pending",
    )
    db.add(lr)
    await db.commit()
    await db.refresh(lr)
    return {"id": str(lr.id), "status": lr.status}


@router.patch("/leave-requests/{request_id}/approve")
async def approve_leave_request(
    request_id: uuid.UUID,
    decision: str = Query(default="approved", pattern=r"^(approved|rejected)$"),
    actor: CurrentUserContext = Depends(require_permissions("attendance:write")),
    db: AsyncSession = Depends(get_db),
):
    lr = await db.get(LeaveRequest, request_id)
    if not lr:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn xin nghỉ.")
    lr.status = decision
    lr.reviewed_by_user_id = actor.user_id

    if decision == "approved":
        enr = (
            await db.execute(
                select(ClassEnrollment).where(
                    ClassEnrollment.student_id == lr.student_id, ClassEnrollment.status == "active"
                )
            )
        ).scalar_one_or_none()
        if enr:
            existing = (
                await db.execute(
                    select(AttendanceRecord).where(
                        AttendanceRecord.student_id == lr.student_id,
                        AttendanceRecord.attendance_date == lr.from_date,
                        AttendanceRecord.session == "morning",
                    )
                )
            ).scalar_one_or_none()
            if existing:
                existing.status = "absent_excused"
                existing.meal_registered = False
            else:
                db.add(
                    AttendanceRecord(
                        student_id=lr.student_id,
                        class_id=enr.class_id,
                        attendance_date=lr.from_date,
                        session="morning",
                        status="absent_excused",
                        check_in_method="parent_request",
                        meal_registered=False,
                        note=lr.reason,
                        marked_by_user_id=actor.user_id,
                    )
                )
    await db.commit()
    return {"id": str(lr.id), "status": lr.status}


# ---------------------------------------------------------------------------
# Module 14: Hạnh kiểm, Sao khen thưởng & Phiếu bé ngoan
# ---------------------------------------------------------------------------
@router.get("/behavior-records")
async def list_behavior_records(
    student_id: uuid.UUID | None = None,
    class_id: uuid.UUID | None = None,
    current_user: CurrentUserContext = Depends(require_permissions("behavior:read")),
    db: AsyncSession = Depends(get_db),
):
    if student_id:
        await assert_student_access(db, current_user, student_id)
    if class_id:
        await assert_class_access(db, current_user, class_id)

    stmt = (
        select(BehaviorRecord, Student)
        .join(Student, Student.id == BehaviorRecord.student_id)
        .order_by(BehaviorRecord.created_at.desc())
    )
    if student_id:
        stmt = stmt.where(BehaviorRecord.student_id == student_id)
    if class_id:
        stmt = stmt.where(BehaviorRecord.class_id == class_id)
    if current_user.student_id or current_user.kid_mode_student_id:
        stmt = stmt.where(BehaviorRecord.student_id == (current_user.kid_mode_student_id or current_user.student_id))

    rows = (await db.execute(stmt.limit(100))).all()
    return [
        {
            "id": str(br.id),
            "student_id": str(br.student_id),
            "student_name": st.full_name,
            "class_id": str(br.class_id),
            "record_type": br.record_type,
            "quality_tag": br.quality_tag,
            "points": br.points,
            "title": br.title,
            "note": br.note,
            "created_at": br.created_at,
        }
        for br, st in rows
    ]


@router.post("/behavior-records", status_code=status.HTTP_201_CREATED)
async def create_behavior_record(
    payload: BehaviorCreate,
    actor: CurrentUserContext = Depends(require_permissions("behavior:write")),
    db: AsyncSession = Depends(get_db),
):
    await assert_class_access(db, actor, payload.class_id)
    rec = BehaviorRecord(**payload.model_dump(), recorded_by_user_id=actor.user_id)
    db.add(rec)
    await db.commit()
    await db.refresh(rec)
    return {"id": str(rec.id), "points": rec.points, "title": rec.title}
