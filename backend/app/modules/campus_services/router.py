from datetime import date
from typing import Any
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUserContext, assert_student_access, require_permissions
from app.db.base import utcnow
from app.db.session import get_db
from app.modules.attendance_behavior.models import AttendanceRecord
from app.modules.campus_services.models import (
    HealthCampaign,
    MealMenu,
    MealMenuItem,
    MedicalVisit,
    StudentHealthProfile,
)
from app.modules.communication.notifications_router import (
    dispatch_notification,
    get_parent_user_ids_for_student,
)
from app.modules.communication.ws import broadcast_to_users
from app.modules.iam.models import Student
from app.modules.organization.models import ClassEnrollment, SchoolClass

router = APIRouter(prefix="/api/v1", tags=["Mod 9 & 16: Thực đơn Bán trú & Y tế"])


class MealDishIn(BaseModel):
    meal_slot: str = Field(default="lunch", pattern=r"^(breakfast|lunch|snack)$")
    dish_name: str = Field(..., min_length=2, max_length=200)
    calories_kcal: int = Field(default=300, ge=20, le=2000)
    ingredients: str | None = None
    allergen_tags: list[str] = Field(default_factory=list)


class MealMenuCreate(BaseModel):
    menu_date: date
    week_label: str | None = None
    title: str = Field(..., min_length=2, max_length=200)
    status: str = "published"
    items: list[MealDishIn]


class HealthProfileUpsert(BaseModel):
    student_id: uuid.UUID
    height_cm: float | None = Field(default=None, ge=50, le=220)
    weight_kg: float | None = Field(default=None, ge=10, le=150)
    blood_type: str | None = None
    allergies: list[str] = Field(default_factory=list)
    chronic_conditions: str | None = None
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None
    last_checkup_at: date | None = None


class MedicalVisitCreate(BaseModel):
    student_id: uuid.UUID
    symptoms: str = Field(..., min_length=2)
    temperature_c: float | None = Field(default=None, ge=34.0, le=43.0)
    action_taken: str = Field(..., min_length=2)
    medication_given: str | None = None


class HealthCampaignCreate(BaseModel):
    academic_year_id: uuid.UUID
    title: str = Field(..., min_length=2, max_length=255)
    campaign_type: str = Field(default="periodic_checkup", pattern=r"^(vaccination|periodic_checkup)$")
    scheduled_date: date
    notes: str | None = None


def _norm_tag(tag: str) -> str:
    return tag.strip().lower()


# ---------------------------------------------------------------------------
# Module 9: Thực đơn bán trú & Cảnh báo dị ứng tự động
# ---------------------------------------------------------------------------
@router.get("/menus")
async def list_menus(
    _: CurrentUserContext = Depends(require_permissions("menus:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(MealMenu).order_by(MealMenu.menu_date.desc()).limit(30))).scalars().all()
    return [
        {
            "id": str(m.id),
            "menu_date": m.menu_date,
            "week_label": m.week_label,
            "title": m.title,
            "status": m.status,
            "items": [
                {
                    "id": str(it.id),
                    "meal_slot": it.meal_slot,
                    "dish_name": it.dish_name,
                    "calories_kcal": it.calories_kcal,
                    "ingredients": it.ingredients,
                    "allergen_tags": it.allergen_tags,
                }
                for it in m.items
            ],
        }
        for m in rows
    ]


@router.post("/menus", status_code=status.HTTP_201_CREATED)
async def create_or_update_menu(
    payload: MealMenuCreate,
    actor: CurrentUserContext = Depends(require_permissions("menus:write")),
    db: AsyncSession = Depends(get_db),
):
    existing = (
        await db.execute(select(MealMenu).where(MealMenu.menu_date == payload.menu_date))
    ).scalar_one_or_none()
    if existing:
        existing.title = payload.title
        existing.week_label = payload.week_label
        existing.status = payload.status
        existing.items.clear()
        await db.flush()
        menu = existing
    else:
        menu = MealMenu(
            menu_date=payload.menu_date,
            week_label=payload.week_label,
            title=payload.title,
            status=payload.status,
            created_by=actor.user_id,
        )
        db.add(menu)
        await db.flush()

    total_kcal = 0
    for d in payload.items:
        total_kcal += d.calories_kcal
        menu.items.append(
            MealMenuItem(
                menu_id=menu.id,
                meal_slot=d.meal_slot,
                dish_name=d.dish_name,
                calories_kcal=d.calories_kcal,
                ingredients=d.ingredients,
                allergen_tags=[_norm_tag(t) for t in d.allergen_tags if t.strip()],
            )
        )
    menu.nutrition_summary_json = {"total_calories_kcal": total_kcal, "dishes_count": len(payload.items)}
    await db.commit()
    await db.refresh(menu)
    return {"id": str(menu.id), "menu_date": str(menu.menu_date), "total_calories_kcal": total_kcal}


@router.get("/menus/{menu_date}/allergy-alerts")
async def get_menu_allergy_alerts(
    menu_date: date,
    _: CurrentUserContext = Depends(require_permissions("menus:read")),
    db: AsyncSession = Depends(get_db),
):
    menu = (
        await db.execute(select(MealMenu).where(MealMenu.menu_date == menu_date))
    ).scalar_one_or_none()

    # Boarding headcount from Mod 13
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
                AttendanceRecord.attendance_date == menu_date,
                AttendanceRecord.session == "morning",
                Student.boarding_enrolled.is_(True),
                (
                    AttendanceRecord.status.in_(["absent_excused", "absent_unexcused"])
                    | AttendanceRecord.meal_registered.is_(False)
                ),
            )
        )
    ).scalar_one()

    if menu is None:
        return {
            "menu_date": str(menu_date),
            "menu_found": False,
            "confirmed_meals_to_cook": max(0, int(total_boarding) - int(absent_boarding)),
            "alerts_count": 0,
            "alerts": [],
        }

    # Gather all dishes with allergens
    dish_tags: dict[str, list[str]] = {}
    for it in menu.items:
        for tag in it.allergen_tags or []:
            norm = _norm_tag(str(tag))
            if norm:
                dish_tags.setdefault(norm, []).append(it.dish_name)

    alerts: list[dict[str, Any]] = []
    if dish_tags:
        profiles = (
            await db.execute(
                select(StudentHealthProfile, Student, SchoolClass.name)
                .join(Student, Student.id == StudentHealthProfile.student_id)
                .outerjoin(
                    ClassEnrollment,
                    (ClassEnrollment.student_id == Student.id) & (ClassEnrollment.status == "active"),
                )
                .outerjoin(SchoolClass, SchoolClass.id == ClassEnrollment.class_id)
                .where(Student.deleted_at.is_(None), Student.status == "active")
            )
        ).all()
        for hp, st, cname in profiles:
            student_allergies = {_norm_tag(str(a)) for a in (hp.allergies_json or [])}
            matched = []
            for allergen in student_allergies:
                if allergen in dish_tags:
                    matched.append({"allergen": allergen, "dishes": dish_tags[allergen]})
            if matched:
                alerts.append(
                    {
                        "student_id": str(st.id),
                        "student_code": st.student_code,
                        "student_name": st.full_name,
                        "class_name": cname or "Chưa xếp lớp",
                        "matched_allergens": matched,
                    }
                )

    return {
        "menu_date": str(menu_date),
        "menu_found": True,
        "menu_title": menu.title,
        "confirmed_meals_to_cook": max(0, int(total_boarding) - int(absent_boarding)),
        "alerts_count": len(alerts),
        "alerts": alerts,
    }


# ---------------------------------------------------------------------------
# Module 16: Y tế học đường
# ---------------------------------------------------------------------------
@router.get("/medical/profiles")
async def list_medical_profiles(
    student_id: uuid.UUID | None = None,
    current_user: CurrentUserContext = Depends(require_permissions("medical:read")),
    db: AsyncSession = Depends(get_db),
):
    if student_id:
        await assert_student_access(db, current_user, student_id)
    stmt = (
        select(StudentHealthProfile, Student)
        .join(Student, Student.id == StudentHealthProfile.student_id)
        .where(Student.deleted_at.is_(None))
        .order_by(Student.full_name)
    )
    if student_id:
        stmt = stmt.where(StudentHealthProfile.student_id == student_id)
    rows = (await db.execute(stmt)).all()
    res = []
    for hp, st in rows:
        bmi = None
        if hp.height_cm and hp.weight_kg and hp.height_cm > 0:
            h_m = hp.height_cm / 100.0
            bmi = round(hp.weight_kg / (h_m * h_m), 1)
        res.append(
            {
                "id": str(hp.id),
                "student_id": str(st.id),
                "student_code": st.student_code,
                "student_name": st.full_name,
                "height_cm": hp.height_cm,
                "weight_kg": hp.weight_kg,
                "bmi": bmi,
                "blood_type": hp.blood_type,
                "allergies": hp.allergies_json,
                "chronic_conditions": hp.chronic_conditions,
                "emergency_contact_name": hp.emergency_contact_name,
                "emergency_contact_phone": hp.emergency_contact_phone,
                "last_checkup_at": hp.last_checkup_at,
            }
        )
    return res


@router.post("/medical/profiles", status_code=status.HTTP_201_CREATED)
async def upsert_medical_profile(
    payload: HealthProfileUpsert,
    _: CurrentUserContext = Depends(require_permissions("medical:write")),
    db: AsyncSession = Depends(get_db),
):
    hp = (
        await db.execute(
            select(StudentHealthProfile).where(StudentHealthProfile.student_id == payload.student_id)
        )
    ).scalar_one_or_none()
    if hp is None:
        hp = StudentHealthProfile(student_id=payload.student_id)
        db.add(hp)
    hp.height_cm = payload.height_cm
    hp.weight_kg = payload.weight_kg
    hp.blood_type = payload.blood_type
    hp.allergies_json = [_norm_tag(a) for a in payload.allergies if a.strip()]
    hp.chronic_conditions = payload.chronic_conditions
    hp.emergency_contact_name = payload.emergency_contact_name
    hp.emergency_contact_phone = payload.emergency_contact_phone
    hp.last_checkup_at = payload.last_checkup_at
    await db.commit()
    await db.refresh(hp)
    return {"id": str(hp.id), "student_id": str(hp.student_id), "allergies": hp.allergies_json}


@router.get("/medical/visits")
async def list_medical_visits(
    student_id: uuid.UUID | None = None,
    current_user: CurrentUserContext = Depends(require_permissions("medical:read")),
    db: AsyncSession = Depends(get_db),
):
    if student_id:
        await assert_student_access(db, current_user, student_id)
    stmt = (
        select(MedicalVisit, Student)
        .join(Student, Student.id == MedicalVisit.student_id)
        .order_by(MedicalVisit.visit_at.desc())
        .limit(100)
    )
    if student_id:
        stmt = stmt.where(MedicalVisit.student_id == student_id)
    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": str(v.id),
            "student_id": str(v.student_id),
            "student_name": st.full_name,
            "visit_at": v.visit_at,
            "symptoms": v.symptoms,
            "temperature_c": v.temperature_c,
            "action_taken": v.action_taken,
            "medication_given": v.medication_given,
            "parent_notified_at": v.parent_notified_at,
        }
        for v, st in rows
    ]


@router.post("/medical/visits", status_code=status.HTTP_201_CREATED)
async def create_medical_visit(
    payload: MedicalVisitCreate,
    actor: CurrentUserContext = Depends(require_permissions("medical:write")),
    db: AsyncSession = Depends(get_db),
):
    st = await db.get(Student, payload.student_id)
    if not st:
        raise HTTPException(status_code=404, detail="Không tìm thấy học sinh.")

    now = utcnow()
    visit = MedicalVisit(
        student_id=payload.student_id,
        visit_at=now,
        symptoms=payload.symptoms,
        temperature_c=payload.temperature_c,
        action_taken=payload.action_taken,
        medication_given=payload.medication_given,
        parent_notified_at=now,
        handled_by_staff_id=actor.staff_id,
    )
    db.add(visit)

    parent_uids = await get_parent_user_ids_for_student(db, payload.student_id)
    if parent_uids:
        await dispatch_notification(
            db,
            title=f"Thông báo Phòng Y tế: Bé {st.full_name}",
            body=(
                f"Triệu chứng: {payload.symptoms}. "
                + (f"Nhiệt độ: {payload.temperature_c}°C. " if payload.temperature_c else "")
                + f"Xử lý tại trường: {payload.action_taken}."
            ),
            category="medical",
            recipient_user_ids=parent_uids,
            sender_user_id=actor.user_id,
            action_url="/parent/menus-medical",
        )
    await db.commit()
    await db.refresh(visit)

    if parent_uids:
        await broadcast_to_users(
            parent_uids,
            {
                "type": "medical_alert",
                "student_id": str(st.id),
                "student_name": st.full_name,
                "symptoms": payload.symptoms,
                "action_taken": payload.action_taken,
            },
        )
    return {"id": str(visit.id), "parent_notified": len(parent_uids) > 0}


@router.get("/medical/campaigns")
async def list_health_campaigns(
    _: CurrentUserContext = Depends(require_permissions("medical:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(HealthCampaign).order_by(HealthCampaign.scheduled_date.desc()))).scalars().all()
    return [
        {
            "id": str(c.id),
            "title": c.title,
            "campaign_type": c.campaign_type,
            "scheduled_date": c.scheduled_date,
            "notes": c.notes,
        }
        for c in rows
    ]


@router.post("/medical/campaigns", status_code=status.HTTP_201_CREATED)
async def create_health_campaign(
    payload: HealthCampaignCreate,
    _: CurrentUserContext = Depends(require_permissions("medical:write")),
    db: AsyncSession = Depends(get_db),
):
    c = HealthCampaign(**payload.model_dump())
    db.add(c)
    await db.commit()
    await db.refresh(c)
    return {"id": str(c.id), "title": c.title}
