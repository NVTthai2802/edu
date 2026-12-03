from datetime import date, datetime
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUserContext, require_permissions
from app.db.session import get_db
from app.modules.curriculum.models import Subject
from app.modules.iam.models import StaffProfile
from app.modules.organization.models import SchoolClass
from app.modules.school_ops.timetable_models import SchoolCalendarEvent, TimetableSlot

router = APIRouter(prefix="/api/v1", tags=["Mod 11: Thời khóa biểu & Lịch trường"])


class TimetableSlotCreate(BaseModel):
    class_id: uuid.UUID
    subject_id: uuid.UUID
    teacher_id: uuid.UUID
    day_of_week: int = Field(..., ge=2, le=7)
    period_number: int = Field(..., ge=1, le=8)
    room_name: str | None = None
    effective_from: date | None = None
    effective_to: date | None = None


class CalendarEventCreate(BaseModel):
    academic_year_id: uuid.UUID
    title: str = Field(..., min_length=2, max_length=255)
    event_type: str = Field(default="weekly_work", pattern=r"^(weekly_work|periodic_exam|holiday)$")
    start_at: datetime
    end_at: datetime
    target_scope: str = "school"
    description: str | None = None


@router.get("/timetables")
async def list_timetables(
    class_id: uuid.UUID | None = None,
    teacher_id: uuid.UUID | None = None,
    _: CurrentUserContext = Depends(require_permissions("timetable:read")),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(TimetableSlot, SchoolClass, Subject, StaffProfile)
        .join(SchoolClass, SchoolClass.id == TimetableSlot.class_id)
        .join(Subject, Subject.id == TimetableSlot.subject_id)
        .join(StaffProfile, StaffProfile.id == TimetableSlot.teacher_id)
        .order_by(TimetableSlot.day_of_week, TimetableSlot.period_number)
    )
    if class_id:
        stmt = stmt.where(TimetableSlot.class_id == class_id)
    if teacher_id:
        stmt = stmt.where(TimetableSlot.teacher_id == teacher_id)

    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": str(slot.id),
            "class_id": str(slot.class_id),
            "class_name": cls.name,
            "subject_id": str(slot.subject_id),
            "subject_name": subj.name,
            "teacher_id": str(slot.teacher_id),
            "teacher_name": sp.full_name,
            "day_of_week": slot.day_of_week,
            "period_number": slot.period_number,
            "room_name": slot.room_name or cls.room_name,
        }
        for slot, cls, subj, sp in rows
    ]


@router.post("/timetables", status_code=status.HTTP_201_CREATED)
async def create_timetable_slot(
    payload: TimetableSlotCreate,
    _: CurrentUserContext = Depends(require_permissions("timetable:write")),
    db: AsyncSession = Depends(get_db),
):
    # Prevent teacher schedule collision
    clash = (
        await db.execute(
            select(TimetableSlot).where(
                TimetableSlot.teacher_id == payload.teacher_id,
                TimetableSlot.day_of_week == payload.day_of_week,
                TimetableSlot.period_number == payload.period_number,
            )
        )
    ).scalar_one_or_none()
    if clash:
        raise HTTPException(
            status_code=409,
            detail="Giáo viên đã có tiết dạy trùng Thứ và Tiết này.",
        )

    slot = TimetableSlot(**payload.model_dump())
    db.add(slot)
    await db.commit()
    await db.refresh(slot)
    return {"id": str(slot.id), "day_of_week": slot.day_of_week, "period_number": slot.period_number}


@router.delete("/timetables/{slot_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_timetable_slot(
    slot_id: uuid.UUID,
    _: CurrentUserContext = Depends(require_permissions("timetable:write")),
    db: AsyncSession = Depends(get_db),
):
    slot = await db.get(TimetableSlot, slot_id)
    if slot:
        await db.delete(slot)
        await db.commit()


@router.get("/calendar-events")
async def list_calendar_events(
    _: CurrentUserContext = Depends(require_permissions("timetable:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(select(SchoolCalendarEvent).order_by(SchoolCalendarEvent.start_at))
    ).scalars().all()
    return [
        {
            "id": str(ev.id),
            "title": ev.title,
            "event_type": ev.event_type,
            "start_at": ev.start_at,
            "end_at": ev.end_at,
            "target_scope": ev.target_scope,
            "description": ev.description,
        }
        for ev in rows
    ]


@router.post("/calendar-events", status_code=status.HTTP_201_CREATED)
async def create_calendar_event(
    payload: CalendarEventCreate,
    _: CurrentUserContext = Depends(require_permissions("timetable:write")),
    db: AsyncSession = Depends(get_db),
):
    ev = SchoolCalendarEvent(**payload.model_dump())
    db.add(ev)
    await db.commit()
    await db.refresh(ev)
    return {"id": str(ev.id), "title": ev.title}
