from datetime import date
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import log_audit_event
from app.core.rbac import CurrentUserContext, require_permissions
from app.core.security import generate_student_qr_token, hash_password
from app.db.session import get_db
from app.modules.iam.models import Role, Student, User, UserRole
from app.modules.organization.models import ClassEnrollment, SchoolClass
from app.modules.school_ops.admissions_models import AdmissionApplication, AdmissionCampaign

router = APIRouter(prefix="/api/v1/admissions", tags=["Mod 7: Tuyển sinh"])


class CampaignCreate(BaseModel):
    academic_year_id: uuid.UUID
    title: str = Field(..., min_length=3, max_length=200)
    target_grade_level: int = Field(default=1, ge=1, le=5)
    quota: int = Field(default=120, ge=1, le=1000)
    opens_at: date
    closes_at: date
    status: str = Field(default="open", pattern=r"^(draft|open|closed)$")


class ApplicationPublicCreate(BaseModel):
    campaign_id: uuid.UUID
    applicant_name: str = Field(..., min_length=2, max_length=200)
    dob: date | None = None
    gender: str = Field(default="unknown", pattern=r"^(male|female|unknown)$")
    parent_name: str = Field(..., min_length=2, max_length=200)
    parent_phone: str = Field(..., min_length=8, max_length=32)
    parent_email: str | None = None
    application_type: str = Field(default="grade_1", pattern=r"^(grade_1|transfer)$")


class AssignRoomsRequest(BaseModel):
    room_prefix: str = Field(default="P.1", max_length=16)
    seats_per_room: int = Field(default=20, ge=1, le=60)


class ScoreApplicationRequest(BaseModel):
    exam_score: float = Field(..., ge=0.0, le=10.0)
    passing_score: float = Field(default=5.0, ge=0.0, le=10.0)


class EnrollApplicationRequest(BaseModel):
    class_id: uuid.UUID
    default_password: str = Field(default="HocSinh@2026", min_length=6, max_length=64)


def _serialize_campaign(c: AdmissionCampaign, total_apps: int = 0) -> dict:
    return {
        "id": str(c.id),
        "academic_year_id": str(c.academic_year_id),
        "title": c.title,
        "target_grade_level": c.target_grade_level,
        "quota": c.quota,
        "opens_at": c.opens_at.isoformat(),
        "closes_at": c.closes_at.isoformat(),
        "status": c.status,
        "applications_count": total_apps,
    }


def _serialize_application(a: AdmissionApplication) -> dict:
    return {
        "id": str(a.id),
        "campaign_id": str(a.campaign_id),
        "applicant_name": a.applicant_name,
        "dob": a.dob.isoformat() if a.dob else None,
        "gender": a.gender,
        "parent_name": a.parent_name,
        "parent_phone": a.parent_phone,
        "parent_email": a.parent_email,
        "application_type": a.application_type,
        "exam_room": a.exam_room,
        "exam_seat": a.exam_seat,
        "exam_score": a.exam_score,
        "status": a.status,
        "created_student_id": str(a.created_student_id) if a.created_student_id else None,
        "created_at": a.created_at.isoformat(),
    }


@router.get("/campaigns/public")
async def list_public_campaigns(db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(
            select(AdmissionCampaign)
            .where(AdmissionCampaign.status == "open")
            .order_by(AdmissionCampaign.opens_at.desc())
        )
    ).scalars().all()
    items = []
    for c in rows:
        cnt = (
            await db.execute(
                select(func.count(AdmissionApplication.id)).where(
                    AdmissionApplication.campaign_id == c.id
                )
            )
        ).scalar_one()
        items.append(_serialize_campaign(c, int(cnt)))
    return {"items": items}


@router.post("/applications", status_code=status.HTTP_201_CREATED)
async def submit_public_application(
    payload: ApplicationPublicCreate,
    db: AsyncSession = Depends(get_db),
):
    """Cổng đăng ký tuyển sinh trực tuyến công khai (không cần đăng nhập)."""
    campaign = await db.get(AdmissionCampaign, payload.campaign_id)
    if not campaign or campaign.status != "open":
        raise HTTPException(
            status_code=400, detail="Đợt tuyển sinh không tồn tại hoặc đã đóng nhận hồ sơ."
        )

    app_row = AdmissionApplication(
        campaign_id=payload.campaign_id,
        applicant_name=payload.applicant_name.strip(),
        dob=payload.dob,
        gender=payload.gender,
        parent_name=payload.parent_name.strip(),
        parent_phone=payload.parent_phone.strip(),
        parent_email=payload.parent_email.strip() if payload.parent_email else None,
        application_type=payload.application_type,
        status="submitted",
    )
    db.add(app_row)
    await db.commit()
    await db.refresh(app_row)
    return _serialize_application(app_row)


@router.get("/campaigns")
async def list_campaigns(
    _: CurrentUserContext = Depends(require_permissions("admissions:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(select(AdmissionCampaign).order_by(AdmissionCampaign.created_at.desc()))
    ).scalars().all()
    items = []
    for c in rows:
        cnt = (
            await db.execute(
                select(func.count(AdmissionApplication.id)).where(
                    AdmissionApplication.campaign_id == c.id
                )
            )
        ).scalar_one()
        items.append(_serialize_campaign(c, int(cnt)))
    return {"items": items}


@router.post("/campaigns", status_code=status.HTTP_201_CREATED)
async def create_campaign(
    payload: CampaignCreate,
    request: Request,
    actor: CurrentUserContext = Depends(require_permissions("admissions:write")),
    db: AsyncSession = Depends(get_db),
):
    campaign = AdmissionCampaign(
        academic_year_id=payload.academic_year_id,
        title=payload.title.strip(),
        target_grade_level=payload.target_grade_level,
        quota=payload.quota,
        opens_at=payload.opens_at,
        closes_at=payload.closes_at,
        status=payload.status,
    )
    db.add(campaign)
    await db.flush()
    await log_audit_event(
        db,
        actor_user_id=actor.user_id,
        actor_role=",".join(actor.roles),
        action="admissions.campaign_create",
        entity_type="admission_campaign",
        entity_id=campaign.id,
        after_data={"title": campaign.title, "quota": campaign.quota},
        request=request,
    )
    await db.commit()
    await db.refresh(campaign)
    return _serialize_campaign(campaign, 0)


@router.get("/applications")
async def list_applications(
    campaign_id: uuid.UUID | None = Query(default=None),
    app_status: str | None = Query(default=None, alias="status"),
    _: CurrentUserContext = Depends(require_permissions("admissions:read")),
    db: AsyncSession = Depends(get_db),
):
    q = select(AdmissionApplication).order_by(AdmissionApplication.created_at.desc())
    if campaign_id:
        q = q.where(AdmissionApplication.campaign_id == campaign_id)
    if app_status:
        q = q.where(AdmissionApplication.status == app_status)
    rows = (await db.execute(q)).scalars().all()
    return {"items": [_serialize_application(r) for r in rows]}


@router.post("/campaigns/{campaign_id}/assign-rooms")
async def assign_exam_rooms(
    campaign_id: uuid.UUID,
    payload: AssignRoomsRequest,
    request: Request,
    actor: CurrentUserContext = Depends(require_permissions("admissions:write")),
    db: AsyncSession = Depends(get_db),
):
    campaign = await db.get(AdmissionCampaign, campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Không tìm thấy đợt tuyển sinh.")

    pending = (
        await db.execute(
            select(AdmissionApplication)
            .where(
                AdmissionApplication.campaign_id == campaign_id,
                AdmissionApplication.status.in_(["submitted", "exam_scheduled"]),
            )
            .order_by(AdmissionApplication.created_at.asc(), AdmissionApplication.applicant_name.asc())
        )
    ).scalars().all()

    assigned = 0
    for idx, app_row in enumerate(pending):
        room_num = idx // payload.seats_per_room + 1
        seat_num = idx % payload.seats_per_room + 1
        app_row.exam_room = f"{payload.room_prefix}{room_num:02d}"
        app_row.exam_seat = seat_num
        app_row.status = "exam_scheduled"
        assigned += 1

    await log_audit_event(
        db,
        actor_user_id=actor.user_id,
        actor_role=",".join(actor.roles),
        action="admissions.assign_rooms",
        entity_type="admission_campaign",
        entity_id=campaign.id,
        after_data={"assigned_count": assigned, "seats_per_room": payload.seats_per_room},
        request=request,
    )
    await db.commit()
    return {
        "campaign_id": str(campaign_id),
        "assigned_count": assigned,
        "items": [_serialize_application(a) for a in pending],
    }


@router.patch("/applications/{app_id}/score")
async def score_application(
    app_id: uuid.UUID,
    payload: ScoreApplicationRequest,
    request: Request,
    actor: CurrentUserContext = Depends(require_permissions("admissions:write")),
    db: AsyncSession = Depends(get_db),
):
    app_row = await db.get(AdmissionApplication, app_id)
    if not app_row:
        raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ tuyển sinh.")
    if app_row.status == "enrolled":
        raise HTTPException(status_code=400, detail="Hồ sơ đã nhập học, không thể sửa điểm.")

    prev_status = app_row.status
    app_row.exam_score = round(payload.exam_score, 2)
    app_row.status = "passed" if payload.exam_score >= payload.passing_score else "rejected"

    await log_audit_event(
        db,
        actor_user_id=actor.user_id,
        actor_role=",".join(actor.roles),
        action="admissions.score",
        entity_type="admission_application",
        entity_id=app_row.id,
        before_data={"status": prev_status},
        after_data={"exam_score": app_row.exam_score, "status": app_row.status},
        request=request,
    )
    await db.commit()
    await db.refresh(app_row)
    return _serialize_application(app_row)


@router.post("/applications/{app_id}/enroll")
async def enroll_passed_applicant(
    app_id: uuid.UUID,
    payload: EnrollApplicationRequest,
    request: Request,
    actor: CurrentUserContext = Depends(require_permissions("admissions:write")),
    db: AsyncSession = Depends(get_db),
):
    """Chuyển đổi tự động thí sinh trúng tuyển -> Tài khoản User + Thẻ QR + Hồ sơ Student + Xếp lớp."""
    app_row = await db.get(AdmissionApplication, app_id)
    if not app_row:
        raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ tuyển sinh.")
    if app_row.created_student_id is not None or app_row.status == "enrolled":
        raise HTTPException(status_code=400, detail="Thí sinh đã được nhập học vào lớp.")
    if app_row.status != "passed":
        raise HTTPException(status_code=400, detail="Chỉ có thể nhập học cho hồ sơ đã trúng tuyển (passed).")

    cls = await db.get(SchoolClass, payload.class_id)
    if not cls or cls.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp học để xếp lớp.")

    student_role = (
        await db.execute(select(Role).where(Role.code == "student"))
    ).scalar_one_or_none()
    if not student_role:
        raise HTTPException(status_code=500, detail="Thiếu vai trò 'student' trong hệ thống RBAC.")

    # Generate unique student code (e.g., HS2601..)
    total_students = (await db.execute(select(func.count(Student.id)))).scalar_one()
    seq = int(total_students) + 1
    while True:
        candidate_code = f"HS26{seq:04d}"
        exists = (
            await db.execute(select(Student.id).where(Student.student_code == candidate_code))
        ).scalar_one_or_none()
        user_exists = (
            await db.execute(select(User.id).where(User.username == candidate_code.lower()))
        ).scalar_one_or_none()
        if exists is None and user_exists is None:
            break
        seq += 1

    username = candidate_code.lower()
    raw_qr, qr_hash = generate_student_qr_token()

    user = User(
        username=username,
        full_name=app_row.applicant_name,
        password_hash=hash_password(payload.default_password),
        phone=app_row.parent_phone,
        is_active=True,
        must_change_password=False,
    )
    db.add(user)
    await db.flush()

    db.add(UserRole(user_id=user.id, role_id=student_role.id))

    student = Student(
        user_id=user.id,
        student_code=candidate_code,
        full_name=app_row.applicant_name,
        dob=app_row.dob,
        gender=app_row.gender,
        qr_login_token_hash=qr_hash,
        qr_token_version=1,
        status="active",
        boarding_enrolled=True,
        notes=f"Tuyển sinh tự động từ hồ sơ {app_row.id} (PH: {app_row.parent_name} - {app_row.parent_phone})",
        created_by=actor.user_id,
    )
    db.add(student)
    await db.flush()

    enrollment = ClassEnrollment(
        class_id=cls.id,
        student_id=student.id,
        status="active",
    )
    db.add(enrollment)

    app_row.created_student_id = student.id
    app_row.status = "enrolled"

    await log_audit_event(
        db,
        actor_user_id=actor.user_id,
        actor_role=",".join(actor.roles),
        action="admissions.enroll",
        entity_type="student",
        entity_id=student.id,
        after_data={
            "application_id": str(app_row.id),
            "student_code": candidate_code,
            "class_id": str(cls.id),
            "class_name": cls.name,
        },
        request=request,
    )
    await db.commit()

    return {
        "application_id": str(app_row.id),
        "student_id": str(student.id),
        "student_code": candidate_code,
        "username": username,
        "qr_raw_token": raw_qr,
        "class_id": str(cls.id),
        "class_name": cls.name,
        "status": "enrolled",
    }
