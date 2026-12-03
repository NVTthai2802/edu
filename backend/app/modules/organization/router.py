import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUserContext, assert_class_access, require_permissions
from app.db.base import utcnow
from app.db.session import get_db
from app.modules.iam.models import StaffProfile, Student
from app.modules.organization.models import (
    AcademicYear,
    ClassEnrollment,
    ClassTeacherAssignment,
    SchoolClass,
)
from app.modules.organization.schemas import (
    AcademicYearCreate,
    AcademicYearOut,
    EnrollmentBatchRequest,
    EnrollmentStudentOut,
    SchoolClassCreate,
    SchoolClassOut,
    SchoolClassUpdate,
    TeacherAssignmentRequest,
)

router = APIRouter(prefix="/api/v1", tags=["Mod 5: Năm học & Lớp học"])


@router.get("/academic-years", response_model=list[AcademicYearOut])
async def list_academic_years(
    _: CurrentUserContext = Depends(require_permissions("classes:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(AcademicYear).order_by(AcademicYear.start_date.desc()))).scalars().all()
    return [AcademicYearOut.model_validate(r) for r in rows]


@router.post("/academic-years", response_model=AcademicYearOut, status_code=status.HTTP_201_CREATED)
async def create_academic_year(
    payload: AcademicYearCreate,
    _: CurrentUserContext = Depends(require_permissions("classes:write")),
    db: AsyncSession = Depends(get_db),
):
    if payload.is_current:
        existing_current = (
            await db.execute(select(AcademicYear).where(AcademicYear.is_current.is_(True)))
        ).scalars().all()
        for y in existing_current:
            y.is_current = False

    year = AcademicYear(**payload.model_dump())
    db.add(year)
    await db.commit()
    await db.refresh(year)
    return AcademicYearOut.model_validate(year)


@router.get("/classes", response_model=list[SchoolClassOut])
async def list_classes(
    academic_year_id: uuid.UUID | None = None,
    grade_level: int | None = None,
    class_type: str | None = None,
    current_user: CurrentUserContext = Depends(require_permissions("classes:read")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(SchoolClass).where(SchoolClass.deleted_at.is_(None)).order_by(
        SchoolClass.grade_level, SchoolClass.name
    )
    if academic_year_id:
        stmt = stmt.where(SchoolClass.academic_year_id == academic_year_id)
    if grade_level:
        stmt = stmt.where(SchoolClass.grade_level == grade_level)
    if class_type:
        stmt = stmt.where(SchoolClass.class_type == class_type)

    classes = (await db.execute(stmt)).scalars().all()
    if not classes:
        return []

    class_ids = [c.id for c in classes]
    counts_rows = (
        await db.execute(
            select(ClassEnrollment.class_id, func.count(ClassEnrollment.id))
            .where(ClassEnrollment.class_id.in_(class_ids), ClassEnrollment.status == "active")
            .group_by(ClassEnrollment.class_id)
        )
    ).all()
    count_map = {cid: int(cnt) for cid, cnt in counts_rows}

    teacher_ids = [c.homeroom_teacher_id for c in classes if c.homeroom_teacher_id]
    teacher_map: dict[uuid.UUID, str] = {}
    if teacher_ids:
        t_rows = (
            await db.execute(select(StaffProfile.id, StaffProfile.full_name).where(StaffProfile.id.in_(teacher_ids)))
        ).all()
        teacher_map = {tid: name for tid, name in t_rows}

    return [
        SchoolClassOut(
            id=c.id,
            academic_year_id=c.academic_year_id,
            grade_level=c.grade_level,
            name=c.name,
            class_type=c.class_type,
            homeroom_teacher_id=c.homeroom_teacher_id,
            homeroom_teacher_name=teacher_map.get(c.homeroom_teacher_id) if c.homeroom_teacher_id else None,
            room_name=c.room_name,
            capacity=c.capacity,
            student_count=count_map.get(c.id, 0),
        )
        for c in classes
    ]


@router.post("/classes", response_model=SchoolClassOut, status_code=status.HTTP_201_CREATED)
async def create_class(
    payload: SchoolClassCreate,
    actor: CurrentUserContext = Depends(require_permissions("classes:write")),
    db: AsyncSession = Depends(get_db),
):
    cls = SchoolClass(**payload.model_dump(), created_by=actor.user_id)
    db.add(cls)
    await db.flush()
    if payload.homeroom_teacher_id:
        db.add(
            ClassTeacherAssignment(
                class_id=cls.id,
                staff_id=payload.homeroom_teacher_id,
                subject_name="Chủ nhiệm",
                role_type="homeroom",
            )
        )
    await db.commit()
    await db.refresh(cls)
    return SchoolClassOut(
        id=cls.id,
        academic_year_id=cls.academic_year_id,
        grade_level=cls.grade_level,
        name=cls.name,
        class_type=cls.class_type,
        homeroom_teacher_id=cls.homeroom_teacher_id,
        room_name=cls.room_name,
        capacity=cls.capacity,
        student_count=0,
    )


@router.patch("/classes/{class_id}", response_model=SchoolClassOut)
async def update_class(
    class_id: uuid.UUID,
    payload: SchoolClassUpdate,
    _: CurrentUserContext = Depends(require_permissions("classes:write")),
    db: AsyncSession = Depends(get_db),
):
    cls = (
        await db.execute(select(SchoolClass).where(SchoolClass.id == class_id, SchoolClass.deleted_at.is_(None)))
    ).scalar_one_or_none()
    if not cls:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp học.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(cls, field, value)
    await db.commit()
    await db.refresh(cls)
    return SchoolClassOut(
        id=cls.id,
        academic_year_id=cls.academic_year_id,
        grade_level=cls.grade_level,
        name=cls.name,
        class_type=cls.class_type,
        homeroom_teacher_id=cls.homeroom_teacher_id,
        room_name=cls.room_name,
        capacity=cls.capacity,
        student_count=0,
    )


@router.get("/classes/{class_id}/enrollments", response_model=list[EnrollmentStudentOut])
async def list_class_enrollments(
    class_id: uuid.UUID,
    current_user: CurrentUserContext = Depends(require_permissions("classes:read")),
    db: AsyncSession = Depends(get_db),
):
    await assert_class_access(db, current_user, class_id)
    rows = (
        await db.execute(
            select(ClassEnrollment, Student)
            .join(Student, Student.id == ClassEnrollment.student_id)
            .where(
                ClassEnrollment.class_id == class_id,
                ClassEnrollment.status == "active",
                Student.deleted_at.is_(None),
            )
            .order_by(Student.full_name)
        )
    ).all()
    return [
        EnrollmentStudentOut(
            enrollment_id=enr.id,
            student_id=st.id,
            student_code=st.student_code,
            full_name=st.full_name,
            gender=st.gender,
            boarding_enrolled=st.boarding_enrolled,
            status=enr.status,
            enrolled_at=enr.enrolled_at,
        )
        for enr, st in rows
    ]


@router.post("/classes/{class_id}/enrollments")
async def enroll_students(
    class_id: uuid.UUID,
    payload: EnrollmentBatchRequest,
    _: CurrentUserContext = Depends(require_permissions("classes:write")),
    db: AsyncSession = Depends(get_db),
):
    cls = (await db.execute(select(SchoolClass).where(SchoolClass.id == class_id))).scalar_one_or_none()
    if not cls:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp học.")

    added = 0
    for sid in payload.student_ids:
        existing = (
            await db.execute(
                select(ClassEnrollment).where(
                    ClassEnrollment.class_id == class_id, ClassEnrollment.student_id == sid
                )
            )
        ).scalar_one_or_none()
        if existing:
            if existing.status != "active":
                existing.status = "active"
                existing.left_at = None
                added += 1
        else:
            db.add(ClassEnrollment(class_id=class_id, student_id=sid, status="active"))
            added += 1

    await db.commit()
    return {"class_id": str(class_id), "enrolled": added}


@router.delete("/classes/{class_id}/enrollments/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_student_from_class(
    class_id: uuid.UUID,
    student_id: uuid.UUID,
    _: CurrentUserContext = Depends(require_permissions("classes:write")),
    db: AsyncSession = Depends(get_db),
):
    enr = (
        await db.execute(
            select(ClassEnrollment).where(
                ClassEnrollment.class_id == class_id, ClassEnrollment.student_id == student_id
            )
        )
    ).scalar_one_or_none()
    if enr:
        enr.status = "withdrawn"
        enr.left_at = utcnow()
        await db.commit()


@router.post("/classes/{class_id}/teacher-assignments")
async def assign_teacher_to_class(
    class_id: uuid.UUID,
    payload: TeacherAssignmentRequest,
    _: CurrentUserContext = Depends(require_permissions("classes:write")),
    db: AsyncSession = Depends(get_db),
):
    cls = (await db.execute(select(SchoolClass).where(SchoolClass.id == class_id))).scalar_one_or_none()
    if not cls:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp học.")

    existing = (
        await db.execute(
            select(ClassTeacherAssignment).where(
                ClassTeacherAssignment.class_id == class_id,
                ClassTeacherAssignment.staff_id == payload.staff_id,
                ClassTeacherAssignment.subject_name == payload.subject_name,
                ClassTeacherAssignment.role_type == payload.role_type,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(
            ClassTeacherAssignment(
                class_id=class_id,
                staff_id=payload.staff_id,
                subject_name=payload.subject_name,
                role_type=payload.role_type,
            )
        )
    if payload.role_type == "homeroom":
        cls.homeroom_teacher_id = payload.staff_id

    await db.commit()
    return {"status": "assigned", "class_id": str(class_id), "staff_id": str(payload.staff_id)}
