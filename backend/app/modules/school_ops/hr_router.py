from datetime import date, timedelta
import io
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
import openpyxl
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import log_audit_event
from app.core.rbac import CurrentUserContext, require_permissions
from app.db.base import utcnow
from app.db.session import get_db
from app.modules.curriculum.models import Subject
from app.modules.iam.models import StaffProfile
from app.modules.organization.models import SchoolClass
from app.modules.school_ops.hr_models import StaffTimesheet, TeachingPeriodLog
from app.modules.school_ops.timetable_models import TimetableSlot

router = APIRouter(prefix="/api/v1/timesheets", tags=["Mod 25: Chấm công & Tiết thực dạy"])


class CheckInOutRequest(BaseModel):
    staff_id: uuid.UUID | None = None
    work_date: date | None = None
    status: str = Field(default="present", pattern=r"^(present|late|leave|absent)$")
    note: str | None = None


class SyncTimetableRequest(BaseModel):
    start_date: date
    end_date: date
    class_id: uuid.UUID | None = None


class TeachingLogCreate(BaseModel):
    teacher_id: uuid.UUID | None = None
    class_id: uuid.UUID
    subject_id: uuid.UUID
    timetable_slot_id: uuid.UUID | None = None
    taught_date: date
    periods_count: int = Field(default=1, ge=1, le=8)
    status: str = Field(default="taught", pattern=r"^(taught|substituted|absent)$")
    substitute_for_teacher_id: uuid.UUID | None = None
    note: str | None = None


def _month_bounds(month_str: str | None) -> tuple[str, date, date]:
    if not month_str:
        today = date.today()
        month_str = f"{today.year:04d}-{today.month:02d}"
    try:
        parts = month_str.split("-")
        year = int(parts[0])
        month = int(parts[1])
        first_day = date(year, month, 1)
        if month == 12:
            next_first = date(year + 1, 1, 1)
        else:
            next_first = date(year, month + 1, 1)
        last_day = next_first - timedelta(days=1)
        return month_str, first_day, last_day
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail="Định dạng tháng phải là YYYY-MM (ví dụ: 2026-09)."
        ) from exc


def _resolve_target_staff_id(
    current_user: CurrentUserContext, requested_staff_id: uuid.UUID | None
) -> uuid.UUID:
    if requested_staff_id is not None:
        if (
            requested_staff_id != current_user.staff_id
            and not current_user.has_permission("timesheets:manage")
        ):
            raise HTTPException(
                status_code=403, detail="Bạn chỉ được chấm công hoặc ghi tiết cho chính mình."
            )
        return requested_staff_id
    if current_user.staff_id is not None:
        return current_user.staff_id
    raise HTTPException(
        status_code=400, detail="Tài khoản chưa gắn hồ sơ cán bộ/giáo viên (staff_id)."
    )


@router.post("/check-in")
async def check_in(
    payload: CheckInOutRequest,
    current_user: CurrentUserContext = Depends(require_permissions("timesheets:write")),
    db: AsyncSession = Depends(get_db),
):
    target_staff_id = _resolve_target_staff_id(current_user, payload.staff_id)
    work_date = payload.work_date or date.today()
    now = utcnow()

    existing = (
        await db.execute(
            select(StaffTimesheet).where(
                StaffTimesheet.staff_id == target_staff_id,
                StaffTimesheet.work_date == work_date,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        existing = StaffTimesheet(
            staff_id=target_staff_id,
            work_date=work_date,
            check_in_at=now,
            status=payload.status,
            note=payload.note,
        )
        db.add(existing)
    else:
        if existing.check_in_at is None:
            existing.check_in_at = now
        existing.status = payload.status
        if payload.note is not None:
            existing.note = payload.note

    await db.commit()
    await db.refresh(existing)
    return {
        "id": str(existing.id),
        "staff_id": str(existing.staff_id),
        "work_date": existing.work_date.isoformat(),
        "check_in_at": existing.check_in_at.isoformat() if existing.check_in_at else None,
        "check_out_at": existing.check_out_at.isoformat() if existing.check_out_at else None,
        "status": existing.status,
        "note": existing.note,
    }


@router.post("/check-out")
async def check_out(
    payload: CheckInOutRequest,
    current_user: CurrentUserContext = Depends(require_permissions("timesheets:write")),
    db: AsyncSession = Depends(get_db),
):
    target_staff_id = _resolve_target_staff_id(current_user, payload.staff_id)
    work_date = payload.work_date or date.today()
    now = utcnow()

    row = (
        await db.execute(
            select(StaffTimesheet).where(
                StaffTimesheet.staff_id == target_staff_id,
                StaffTimesheet.work_date == work_date,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        row = StaffTimesheet(
            staff_id=target_staff_id,
            work_date=work_date,
            check_in_at=now,
            check_out_at=now,
            status=payload.status,
            note=payload.note,
        )
        db.add(row)
    else:
        row.check_out_at = now
        if payload.note is not None:
            row.note = payload.note

    await db.commit()
    await db.refresh(row)
    return {
        "id": str(row.id),
        "staff_id": str(row.staff_id),
        "work_date": row.work_date.isoformat(),
        "check_in_at": row.check_in_at.isoformat() if row.check_in_at else None,
        "check_out_at": row.check_out_at.isoformat() if row.check_out_at else None,
        "status": row.status,
        "note": row.note,
    }


@router.get("")
async def list_timesheets(
    staff_id: uuid.UUID | None = Query(default=None),
    month: str | None = Query(default=None),
    current_user: CurrentUserContext = Depends(require_permissions("timesheets:read")),
    db: AsyncSession = Depends(get_db),
):
    q = (
        select(StaffTimesheet, StaffProfile)
        .join(StaffProfile, StaffProfile.id == StaffTimesheet.staff_id)
        .order_by(StaffTimesheet.work_date.desc(), StaffProfile.full_name.asc())
    )
    if not current_user.has_permission("timesheets:manage"):
        if current_user.staff_id is None:
            return {"items": []}
        q = q.where(StaffTimesheet.staff_id == current_user.staff_id)
    elif staff_id is not None:
        q = q.where(StaffTimesheet.staff_id == staff_id)

    if month:
        _, first_day, last_day = _month_bounds(month)
        q = q.where(StaffTimesheet.work_date >= first_day, StaffTimesheet.work_date <= last_day)

    rows = (await db.execute(q.limit(500))).all()
    return {
        "items": [
            {
                "id": str(ts.id),
                "staff_id": str(ts.staff_id),
                "staff_code": st.staff_code,
                "staff_name": st.full_name,
                "department": st.department,
                "work_date": ts.work_date.isoformat(),
                "check_in_at": ts.check_in_at.isoformat() if ts.check_in_at else None,
                "check_out_at": ts.check_out_at.isoformat() if ts.check_out_at else None,
                "status": ts.status,
                "note": ts.note,
            }
            for ts, st in rows
        ]
    }


@router.post("/sync-from-timetable")
async def sync_teaching_logs_from_timetable(
    payload: SyncTimetableRequest,
    request: Request,
    actor: CurrentUserContext = Depends(require_permissions("timesheets:manage")),
    db: AsyncSession = Depends(get_db),
):
    """Đồng bộ tự động tiết thực dạy từ Thời khóa biểu (Mod 11) trong khoảng ngày."""
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="end_date phải lớn hơn hoặc bằng start_date.")
    if (payload.end_date - payload.start_date).days > 62:
        raise HTTPException(status_code=400, detail="Chỉ đồng bộ tối đa 62 ngày mỗi lần.")

    slots_q = select(TimetableSlot)
    if payload.class_id:
        slots_q = slots_q.where(TimetableSlot.class_id == payload.class_id)
    slots = (await db.execute(slots_q)).scalars().all()

    slots_by_dow: dict[int, list[TimetableSlot]] = {}
    for s in slots:
        slots_by_dow.setdefault(s.day_of_week, []).append(s)

    existing_rows = (
        await db.execute(
            select(TeachingPeriodLog).where(
                TeachingPeriodLog.taught_date >= payload.start_date,
                TeachingPeriodLog.taught_date <= payload.end_date,
            )
        )
    ).scalars().all()
    existing_keys = {
        (r.timetable_slot_id, r.taught_date)
        for r in existing_rows
        if r.timetable_slot_id is not None
    }

    created_count = 0
    cur = payload.start_date
    while cur <= payload.end_date:
        # Python weekday: Mon=0 .. Sat=5, Sun=6 -> Timetable day_of_week: 2..7
        if cur.weekday() <= 5:
            dow = cur.weekday() + 2
            for s in slots_by_dow.get(dow, []):
                if s.effective_from and cur < s.effective_from:
                    continue
                if s.effective_to and cur > s.effective_to:
                    continue
                if (s.id, cur) in existing_keys:
                    continue
                db.add(
                    TeachingPeriodLog(
                        teacher_id=s.teacher_id,
                        class_id=s.class_id,
                        subject_id=s.subject_id,
                        timetable_slot_id=s.id,
                        taught_date=cur,
                        periods_count=1,
                        status="taught",
                        note="Đồng bộ tự động từ TKB Mod 11",
                    )
                )
                existing_keys.add((s.id, cur))
                created_count += 1
        cur += timedelta(days=1)

    await log_audit_event(
        db,
        actor_user_id=actor.user_id,
        actor_role=",".join(actor.roles),
        action="timesheets.sync_timetable",
        entity_type="teaching_period_log",
        after_data={
            "start_date": payload.start_date.isoformat(),
            "end_date": payload.end_date.isoformat(),
            "created_count": created_count,
        },
        request=request,
    )
    await db.commit()
    return {
        "start_date": payload.start_date.isoformat(),
        "end_date": payload.end_date.isoformat(),
        "created_count": created_count,
    }


@router.post("/teaching-logs", status_code=status.HTTP_201_CREATED)
async def create_teaching_log(
    payload: TeachingLogCreate,
    current_user: CurrentUserContext = Depends(require_permissions("timesheets:write")),
    db: AsyncSession = Depends(get_db),
):
    teacher_id = _resolve_target_staff_id(current_user, payload.teacher_id)
    cls = await db.get(SchoolClass, payload.class_id)
    subj = await db.get(Subject, payload.subject_id)
    if not cls or not subj:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp học hoặc môn học.")

    row = TeachingPeriodLog(
        teacher_id=teacher_id,
        class_id=payload.class_id,
        subject_id=payload.subject_id,
        timetable_slot_id=payload.timetable_slot_id,
        taught_date=payload.taught_date,
        periods_count=payload.periods_count,
        status=payload.status,
        substitute_for_teacher_id=payload.substitute_for_teacher_id,
        note=payload.note,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {
        "id": str(row.id),
        "teacher_id": str(row.teacher_id),
        "class_id": str(row.class_id),
        "subject_id": str(row.subject_id),
        "taught_date": row.taught_date.isoformat(),
        "periods_count": row.periods_count,
        "status": row.status,
        "substitute_for_teacher_id": (
            str(row.substitute_for_teacher_id) if row.substitute_for_teacher_id else None
        ),
        "note": row.note,
    }


async def _build_monthly_summary(
    db: AsyncSession,
    month_str: str | None,
    restrict_staff_id: uuid.UUID | None = None,
) -> tuple[str, list[dict]]:
    resolved_month, first_day, last_day = _month_bounds(month_str)

    staff_q = select(StaffProfile).where(StaffProfile.deleted_at.is_(None)).order_by(StaffProfile.staff_code.asc())
    if restrict_staff_id is not None:
        staff_q = staff_q.where(StaffProfile.id == restrict_staff_id)
    staff_rows = (await db.execute(staff_q)).scalars().all()
    if not staff_rows:
        return resolved_month, []

    staff_ids = [s.id for s in staff_rows]

    ts_rows = (
        await db.execute(
            select(StaffTimesheet.staff_id, StaffTimesheet.status, func.count(StaffTimesheet.id))
            .where(
                StaffTimesheet.staff_id.in_(staff_ids),
                StaffTimesheet.work_date >= first_day,
                StaffTimesheet.work_date <= last_day,
            )
            .group_by(StaffTimesheet.staff_id, StaffTimesheet.status)
        )
    ).all()
    ts_map: dict[uuid.UUID, dict[str, int]] = {}
    for sid, st_status, cnt in ts_rows:
        ts_map.setdefault(sid, {})[st_status] = int(cnt)

    tp_rows = (
        await db.execute(
            select(
                TeachingPeriodLog.teacher_id,
                TeachingPeriodLog.status,
                func.coalesce(func.sum(TeachingPeriodLog.periods_count), 0),
            )
            .where(
                TeachingPeriodLog.teacher_id.in_(staff_ids),
                TeachingPeriodLog.taught_date >= first_day,
                TeachingPeriodLog.taught_date <= last_day,
            )
            .group_by(TeachingPeriodLog.teacher_id, TeachingPeriodLog.status)
        )
    ).all()
    tp_map: dict[uuid.UUID, dict[str, int]] = {}
    for tid, tp_status, total_p in tp_rows:
        tp_map.setdefault(tid, {})[tp_status] = int(total_p)

    items = []
    for st in staff_rows:
        tstats = ts_map.get(st.id, {})
        pstats = tp_map.get(st.id, {})
        taught_p = pstats.get("taught", 0)
        sub_p = pstats.get("substituted", 0)
        absent_p = pstats.get("absent", 0)
        items.append(
            {
                "staff_id": str(st.id),
                "staff_code": st.staff_code,
                "full_name": st.full_name,
                "staff_type": st.staff_type,
                "department": st.department,
                "present_days": tstats.get("present", 0),
                "late_days": tstats.get("late", 0),
                "leave_days": tstats.get("leave", 0),
                "taught_periods": taught_p,
                "substituted_periods": sub_p,
                "absent_periods": absent_p,
                "total_payable_periods": taught_p + sub_p,
            }
        )
    return resolved_month, items


@router.get("/teaching-summary")
async def get_teaching_summary(
    month: str | None = Query(default=None),
    current_user: CurrentUserContext = Depends(require_permissions("timesheets:read")),
    db: AsyncSession = Depends(get_db),
):
    restrict = None if current_user.has_permission("timesheets:manage") else current_user.staff_id
    if not current_user.has_permission("timesheets:manage") and restrict is None:
        return {"month": month or "", "items": []}
    resolved_month, items = await _build_monthly_summary(db, month, restrict)
    return {"month": resolved_month, "items": items}


@router.get("/export-excel")
async def export_timesheets_excel(
    month: str | None = Query(default=None),
    _: CurrentUserContext = Depends(require_permissions("timesheets:manage")),
    db: AsyncSession = Depends(get_db),
):
    resolved_month, items = await _build_monthly_summary(db, month, None)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f"ChamCong_{resolved_month}"
    ws.append(
        [
            "STT",
            "Mã CB/GV",
            "Họ và tên",
            "Phân loại",
            "Phòng/Tổ",
            "Ngày có mặt",
            "Đi muộn",
            "Nghỉ phép",
            "Tiết chính khóa",
            "Tiết dạy thay",
            "Tiết nghỉ",
            "Tổng tiết quy đổi",
        ]
    )
    for idx, row in enumerate(items, start=1):
        ws.append(
            [
                idx,
                row["staff_code"],
                row["full_name"],
                row["staff_type"],
                row["department"],
                row["present_days"],
                row["late_days"],
                row["leave_days"],
                row["taught_periods"],
                row["substituted_periods"],
                row["absent_periods"],
                row["total_payable_periods"],
            ]
        )

    buf = io.BytesIO()
    wb.save(buf)
    return Response(
        content=buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="bang_cong_tiet_day_{resolved_month}.xlsx"'
        },
    )
