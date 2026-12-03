from datetime import date, datetime
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUserContext, assert_student_access, require_permissions
from app.db.session import get_db
from app.modules.iam.models import StaffProfile, Student, User
from app.modules.school_ops.models import (
    Club,
    ClubAttendance,
    ClubEnrollment,
    EventRegistration,
    InternalTask,
    SchoolEvent,
)

router = APIRouter(prefix="/api/v1", tags=["Mod 10, 12, 21: Công việc, Sự kiện & CLB"])


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    description: str | None = None
    assigned_to_user_id: uuid.UUID
    department: str | None = None
    due_at: datetime | None = None


class TaskProgressPatch(BaseModel):
    progress_percent: int = Field(..., ge=0, le=100)
    status: str = Field(..., pattern=r"^(todo|in_progress|submitted|completed)$")
    evidence_notes: str | None = None


class EventCreate(BaseModel):
    academic_year_id: uuid.UUID
    title: str = Field(..., min_length=2, max_length=255)
    description: str | None = None
    event_date: datetime
    location: str | None = None
    requires_parent_consent: bool = True
    target_grade_levels: list[int] = Field(default_factory=lambda: [1, 2, 3, 4, 5])


class EventConsentRequest(BaseModel):
    student_id: uuid.UUID
    consent_status: str = Field(..., pattern=r"^(approved|declined)$")


class EventAttendanceRequest(BaseModel):
    student_id: uuid.UUID
    attended: bool = True


class ClubCreate(BaseModel):
    academic_year_id: uuid.UUID
    name: str = Field(..., min_length=2, max_length=200)
    category: str = "stem"
    coach_staff_id: uuid.UUID | None = None
    schedule_text: str
    max_capacity: int = Field(default=25, ge=5, le=100)


class ClubEnrollRequest(BaseModel):
    student_id: uuid.UUID


class ClubAttendanceRequest(BaseModel):
    student_id: uuid.UUID
    session_date: date
    status: str = Field(default="present", pattern=r"^(present|absent)$")


# ---------------------------------------------------------------------------
# Module 10: Công việc nội bộ
# ---------------------------------------------------------------------------
@router.get("/tasks")
async def list_tasks(
    current_user: CurrentUserContext = Depends(require_permissions("tasks:read")),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(InternalTask, User)
        .join(User, User.id == InternalTask.assigned_to_user_id)
        .order_by(InternalTask.created_at.desc())
    )
    if not current_user.has_any_role("admin_bgh", "head_of_dept"):
        stmt = stmt.where(
            (InternalTask.assigned_to_user_id == current_user.user_id)
            | (InternalTask.assigned_by_user_id == current_user.user_id)
        )
    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": str(t.id),
            "title": t.title,
            "description": t.description,
            "assigned_to_user_id": str(t.assigned_to_user_id),
            "assignee_name": u.full_name,
            "department": t.department,
            "due_at": t.due_at,
            "progress_percent": t.progress_percent,
            "status": t.status,
            "evidence_notes": t.evidence_notes,
        }
        for t, u in rows
    ]


@router.post("/tasks", status_code=status.HTTP_201_CREATED)
async def create_task(
    payload: TaskCreate,
    actor: CurrentUserContext = Depends(require_permissions("tasks:write")),
    db: AsyncSession = Depends(get_db),
):
    t = InternalTask(
        title=payload.title,
        description=payload.description,
        assigned_by_user_id=actor.user_id,
        assigned_to_user_id=payload.assigned_to_user_id,
        department=payload.department,
        due_at=payload.due_at,
        status="todo",
    )
    db.add(t)
    await db.commit()
    await db.refresh(t)
    return {"id": str(t.id), "title": t.title, "status": t.status}


@router.patch("/tasks/{task_id}/progress")
async def update_task_progress(
    task_id: uuid.UUID,
    payload: TaskProgressPatch,
    _: CurrentUserContext = Depends(require_permissions("tasks:write")),
    db: AsyncSession = Depends(get_db),
):
    t = await db.get(InternalTask, task_id)
    if not t:
        raise HTTPException(status_code=404, detail="Không tìm thấy công việc.")
    t.progress_percent = payload.progress_percent
    t.status = payload.status
    if payload.evidence_notes is not None:
        t.evidence_notes = payload.evidence_notes
    await db.commit()
    return {"id": str(t.id), "progress_percent": t.progress_percent, "status": t.status}


# ---------------------------------------------------------------------------
# Module 12: Sự kiện & Dã ngoại
# ---------------------------------------------------------------------------
@router.get("/events")
async def list_events(
    _: CurrentUserContext = Depends(require_permissions("events:read")),
    db: AsyncSession = Depends(get_db),
):
    events = (await db.execute(select(SchoolEvent).order_by(SchoolEvent.event_date.desc()))).scalars().all()
    res = []
    for ev in events:
        approved_cnt = (
            await db.execute(
                select(func.count(EventRegistration.id)).where(
                    EventRegistration.event_id == ev.id, EventRegistration.consent_status == "approved"
                )
            )
        ).scalar_one()
        res.append(
            {
                "id": str(ev.id),
                "title": ev.title,
                "description": ev.description,
                "event_date": ev.event_date,
                "location": ev.location,
                "requires_parent_consent": ev.requires_parent_consent,
                "approved_count": int(approved_cnt),
                "status": ev.status,
            }
        )
    return res


@router.post("/events", status_code=status.HTTP_201_CREATED)
async def create_event(
    payload: EventCreate,
    _: CurrentUserContext = Depends(require_permissions("events:write")),
    db: AsyncSession = Depends(get_db),
):
    ev = SchoolEvent(
        academic_year_id=payload.academic_year_id,
        title=payload.title,
        description=payload.description,
        event_date=payload.event_date,
        location=payload.location,
        requires_parent_consent=payload.requires_parent_consent,
        target_grade_levels_json=payload.target_grade_levels,
    )
    db.add(ev)
    await db.commit()
    await db.refresh(ev)
    return {"id": str(ev.id), "title": ev.title}


@router.post("/events/{event_id}/consent")
async def submit_event_consent(
    event_id: uuid.UUID,
    payload: EventConsentRequest,
    current_user: CurrentUserContext = Depends(require_permissions("events:consent")),
    db: AsyncSession = Depends(get_db),
):
    await assert_student_access(db, current_user, payload.student_id)
    reg = (
        await db.execute(
            select(EventRegistration).where(
                EventRegistration.event_id == event_id,
                EventRegistration.student_id == payload.student_id,
            )
        )
    ).scalar_one_or_none()
    if reg:
        reg.consent_status = payload.consent_status
    else:
        reg = EventRegistration(
            event_id=event_id,
            student_id=payload.student_id,
            parent_id=current_user.parent_id,
            consent_status=payload.consent_status,
        )
        db.add(reg)
    await db.commit()
    return {"event_id": str(event_id), "student_id": str(payload.student_id), "consent_status": reg.consent_status}


@router.post("/events/{event_id}/attendance")
async def mark_event_attendance(
    event_id: uuid.UUID,
    payload: EventAttendanceRequest,
    _: CurrentUserContext = Depends(require_permissions("events:write")),
    db: AsyncSession = Depends(get_db),
):
    reg = (
        await db.execute(
            select(EventRegistration).where(
                EventRegistration.event_id == event_id,
                EventRegistration.student_id == payload.student_id,
            )
        )
    ).scalar_one_or_none()
    if reg:
        reg.attended = payload.attended
    else:
        db.add(
            EventRegistration(
                event_id=event_id,
                student_id=payload.student_id,
                consent_status="approved",
                attended=payload.attended,
            )
        )
    await db.commit()
    return {"status": "recorded"}


# ---------------------------------------------------------------------------
# Module 21: Câu lạc bộ & Ngoại khóa
# ---------------------------------------------------------------------------
@router.get("/clubs")
async def list_clubs(
    _: CurrentUserContext = Depends(require_permissions("clubs:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(Club, StaffProfile)
            .outerjoin(StaffProfile, StaffProfile.id == Club.coach_staff_id)
            .order_by(Club.name)
        )
    ).all()
    res = []
    for club, coach in rows:
        enrolled_cnt = (
            await db.execute(
                select(func.count(ClubEnrollment.id)).where(
                    ClubEnrollment.club_id == club.id, ClubEnrollment.status == "active"
                )
            )
        ).scalar_one()
        res.append(
            {
                "id": str(club.id),
                "name": club.name,
                "category": club.category,
                "coach_name": coach.full_name if coach else "Giáo viên CLB",
                "schedule_text": club.schedule_text,
                "max_capacity": club.max_capacity,
                "enrolled_count": int(enrolled_cnt),
                "status": club.status,
            }
        )
    return res


@router.post("/clubs", status_code=status.HTTP_201_CREATED)
async def create_club(
    payload: ClubCreate,
    _: CurrentUserContext = Depends(require_permissions("clubs:write")),
    db: AsyncSession = Depends(get_db),
):
    c = Club(**payload.model_dump())
    db.add(c)
    await db.commit()
    await db.refresh(c)
    return {"id": str(c.id), "name": c.name}


@router.post("/clubs/{club_id}/enroll")
async def enroll_in_club(
    club_id: uuid.UUID,
    payload: ClubEnrollRequest,
    current_user: CurrentUserContext = Depends(require_permissions("clubs:enroll")),
    db: AsyncSession = Depends(get_db),
):
    await assert_student_access(db, current_user, payload.student_id)
    club = await db.get(Club, club_id)
    if not club:
        raise HTTPException(status_code=404, detail="Không tìm thấy CLB.")

    enrolled_cnt = (
        await db.execute(
            select(func.count(ClubEnrollment.id)).where(
                ClubEnrollment.club_id == club_id, ClubEnrollment.status == "active"
            )
        )
    ).scalar_one()
    if int(enrolled_cnt) >= club.max_capacity:
        raise HTTPException(status_code=409, detail="Câu lạc bộ đã đủ sĩ số.")

    existing = (
        await db.execute(
            select(ClubEnrollment).where(
                ClubEnrollment.club_id == club_id, ClubEnrollment.student_id == payload.student_id
            )
        )
    ).scalar_one_or_none()
    if existing:
        existing.status = "active"
    else:
        db.add(
            ClubEnrollment(
                club_id=club_id, student_id=payload.student_id, parent_id=current_user.parent_id
            )
        )
    await db.commit()
    return {"status": "enrolled", "club_id": str(club_id)}


@router.post("/clubs/{club_id}/attendance")
async def mark_club_attendance(
    club_id: uuid.UUID,
    payload: ClubAttendanceRequest,
    _: CurrentUserContext = Depends(require_permissions("clubs:write")),
    db: AsyncSession = Depends(get_db),
):
    existing = (
        await db.execute(
            select(ClubAttendance).where(
                ClubAttendance.club_id == club_id,
                ClubAttendance.student_id == payload.student_id,
                ClubAttendance.session_date == payload.session_date,
            )
        )
    ).scalar_one_or_none()
    if existing:
        existing.status = payload.status
    else:
        db.add(ClubAttendance(club_id=club_id, **payload.model_dump()))
    await db.commit()
    return {"status": "recorded"}
