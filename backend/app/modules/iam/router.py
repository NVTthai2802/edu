from datetime import timedelta
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import log_audit_event
from app.core.audit_models import AuditLog
from app.core.config import get_settings
from app.core.rate_limit import rate_limiter
from app.core.rbac import (
    CurrentUserContext,
    assert_student_access,
    get_current_user,
    require_permissions,
)
from app.core.security import (
    create_jwt_token,
    decode_jwt_token,
    generate_invite_code,
    generate_student_qr_token,
    hash_password,
    hash_pin,
    hash_token_sha256,
    verify_password,
    verify_pin,
)
from app.db.base import utcnow
from app.db.session import get_db
from app.modules.iam.models import (
    ParentalConsent,
    ParentInviteCode,
    ParentProfile,
    ParentStudentLink,
    Permission,
    Role,
    RolePermission,
    StaffProfile,
    Student,
    User,
    UserRole,
)
from app.modules.iam.schemas import (
    AuditLogOut,
    ChangePasswordRequest,
    ClaimInviteRequest,
    EnterKidModeRequest,
    LoginRequest,
    ParentalConsentOut,
    ParentalConsentUpdate,
    ParentCreate,
    ParentOut,
    ParentUpdate,
    PermissionOut,
    RefreshRequest,
    RoleOut,
    RolePermissionsUpdate,
    SetPinRequest,
    StaffCreate,
    StaffOut,
    StaffUpdate,
    StudentCreate,
    StudentOut,
    StudentQRLoginRequest,
    StudentUpdate,
    TokenResponse,
    VerifyPinRequest,
)
from app.modules.iam.service import (
    authenticate_password,
    authenticate_student_qr,
    build_qr_png_data_url,
    import_students_from_excel,
    serialize_user_summary,
)
from app.modules.organization.models import ClassEnrollment, SchoolClass

router = APIRouter(prefix="/api/v1", tags=["IAM & Mod 1-4"])


# ---------------------------------------------------------------------------
# Auth, Kid Mode PIN, Student QR & RBAC
# ---------------------------------------------------------------------------
@router.post("/auth/login", response_model=TokenResponse, dependencies=[rate_limiter("auth_login", limit=30, window_seconds=60)])
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    settings = get_settings()
    user, access, refresh = await authenticate_password(db, payload.identifier, payload.password)
    summary = await serialize_user_summary(db, user)
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in=settings.jwt_access_minutes * 60,
        user=summary,
    )


@router.post("/auth/refresh", response_model=TokenResponse)
async def refresh_token(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    settings = get_settings()
    try:
        decoded = decode_jwt_token(payload.refresh_token)
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Refresh token không hợp lệ.") from exc
    if decoded.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Token không phải refresh token.")

    user = (
        await db.execute(select(User).where(User.id == uuid.UUID(str(decoded["sub"]))))
    ).scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Tài khoản không hợp lệ.")

    access = create_jwt_token(str(user.id), token_type="access")
    new_refresh = create_jwt_token(str(user.id), token_type="refresh")
    summary = await serialize_user_summary(db, user)
    return TokenResponse(
        access_token=access,
        refresh_token=new_refresh,
        expires_in=settings.jwt_access_minutes * 60,
        user=summary,
    )


@router.post("/auth/qr-student-login", response_model=TokenResponse, dependencies=[rate_limiter("qr_login", limit=40, window_seconds=60)])
async def qr_student_login(payload: StudentQRLoginRequest, db: AsyncSession = Depends(get_db)):
    settings = get_settings()
    user, access = await authenticate_student_qr(db, payload.qr_token)
    summary = await serialize_user_summary(db, user)
    return TokenResponse(
        access_token=access,
        expires_in=settings.jwt_access_minutes * 60,
        user=summary,
    )


@router.post("/auth/kid-mode/enter", response_model=TokenResponse)
async def enter_kid_mode(
    payload: EnterKidModeRequest,
    current_user: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.parent_id:
        raise HTTPException(status_code=403, detail="Chỉ tài khoản Phụ huynh mới bật được Kid Mode.")

    link = (
        await db.execute(
            select(ParentStudentLink).where(
                ParentStudentLink.parent_id == current_user.parent_id,
                ParentStudentLink.student_id == payload.student_id,
            )
        )
    ).scalar_one_or_none()
    if link is None:
        raise HTTPException(status_code=403, detail="Học sinh này không liên kết với phụ huynh.")

    user = (await db.execute(select(User).where(User.id == current_user.user_id))).scalar_one()
    settings = get_settings()
    kid_token = create_jwt_token(
        str(user.id),
        token_type="kid_mode",
        extra_claims={"kid_student_id": str(payload.student_id)},
    )
    summary = await serialize_user_summary(db, user, kid_student_id=payload.student_id)
    return TokenResponse(
        access_token=kid_token,
        expires_in=settings.kid_mode_jwt_minutes * 60,
        user=summary,
    )


@router.post("/auth/verify-pin")
async def verify_kid_pin(
    payload: VerifyPinRequest,
    current_user: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user = (await db.execute(select(User).where(User.id == current_user.user_id))).scalar_one()
    if not user.parent_profile:
        raise HTTPException(status_code=403, detail="Tài khoản không phải phụ huynh.")

    if not verify_pin(payload.pin, user.parent_profile.kid_mode_pin_hash):
        raise HTTPException(status_code=403, detail="Mã PIN chưa đúng.")

    # Issue a fresh full parent access token when exiting Kid Mode
    settings = get_settings()
    access = create_jwt_token(str(user.id), token_type="access")
    summary = await serialize_user_summary(db, user)
    return {
        "verified": True,
        "access_token": access,
        "expires_in": settings.jwt_access_minutes * 60,
        "user": summary,
    }


@router.put("/auth/kid-mode/pin")
async def set_kid_mode_pin(
    payload: SetPinRequest,
    current_user: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user.token_type == "kid_mode":
        raise HTTPException(status_code=403, detail="Hãy thoát Kid Mode trước khi đổi mã PIN.")
    user = (await db.execute(select(User).where(User.id == current_user.user_id))).scalar_one()
    if not user.parent_profile:
        raise HTTPException(status_code=403, detail="Chỉ phụ huynh mới thiết lập được mã PIN.")
    user.parent_profile.kid_mode_pin_hash = hash_pin(payload.pin)
    await db.commit()
    return {"status": "ok", "has_pin": True}


@router.post("/auth/change-password")
async def change_password(
    payload: ChangePasswordRequest,
    current_user: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user = (await db.execute(select(User).where(User.id == current_user.user_id))).scalar_one()
    if not user.password_hash or not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Mật khẩu hiện tại không đúng.")
    user.password_hash = hash_password(payload.new_password)
    user.must_change_password = False
    await db.commit()
    return {"status": "ok"}


@router.get("/auth/me")
async def get_me(
    current_user: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user = (await db.execute(select(User).where(User.id == current_user.user_id))).scalar_one()
    return await serialize_user_summary(db, user, kid_student_id=current_user.kid_mode_student_id)


@router.get("/auth/me/permissions")
async def get_my_permissions(current_user: CurrentUserContext = Depends(get_current_user)):
    return {
        "roles": current_user.roles,
        "permissions": sorted(current_user.permissions),
        "token_type": current_user.token_type,
    }


@router.get("/admin/roles", response_model=list[RoleOut])
async def list_roles(
    _: CurrentUserContext = Depends(require_permissions("rbac:manage")),
    db: AsyncSession = Depends(get_db),
):
    roles = (await db.execute(select(Role).order_by(Role.code))).scalars().all()
    return [
        RoleOut(
            id=r.id,
            code=r.code,
            name=r.name,
            description=r.description,
            permissions=sorted(rp.permission.code for rp in r.role_permissions if rp.permission),
        )
        for r in roles
    ]


@router.get("/admin/permissions", response_model=list[PermissionOut])
async def list_permissions(
    _: CurrentUserContext = Depends(require_permissions("rbac:manage")),
    db: AsyncSession = Depends(get_db),
):
    perms = (await db.execute(select(Permission).order_by(Permission.module_group, Permission.code))).scalars().all()
    return [PermissionOut.model_validate(p) for p in perms]


@router.post("/admin/roles/{role_id}/permissions", response_model=RoleOut)
async def update_role_permissions(
    role_id: uuid.UUID,
    payload: RolePermissionsUpdate,
    request: Request,
    actor: CurrentUserContext = Depends(require_permissions("rbac:manage")),
    db: AsyncSession = Depends(get_db),
):
    role = (await db.execute(select(Role).where(Role.id == role_id))).scalar_one_or_none()
    if role is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy vai trò.")

    before_codes = sorted(rp.permission.code for rp in role.role_permissions if rp.permission)
    perms = (
        await db.execute(select(Permission).where(Permission.code.in_(payload.permission_codes)))
    ).scalars().all()

    role.role_permissions.clear()
    await db.flush()
    for p in perms:
        role.role_permissions.append(RolePermission(role_id=role.id, permission_id=p.id))

    await log_audit_event(
        db,
        actor_user_id=actor.user_id,
        actor_role=",".join(actor.roles),
        action="rbac.update_role_permissions",
        entity_type="role",
        entity_id=role.id,
        before_data={"permissions": before_codes},
        after_data={"permissions": sorted(p.code for p in perms)},
        request=request,
    )
    await db.commit()
    await db.refresh(role)
    return RoleOut(
        id=role.id,
        code=role.code,
        name=role.name,
        description=role.description,
        permissions=sorted(rp.permission.code for rp in role.role_permissions if rp.permission),
    )


@router.get("/admin/audit-logs", response_model=list[AuditLogOut])
async def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    _: CurrentUserContext = Depends(require_permissions("audit:read")),
    db: AsyncSession = Depends(get_db),
):
    logs = (
        await db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit))
    ).scalars().all()
    return [AuditLogOut.model_validate(item) for item in logs]


# ---------------------------------------------------------------------------
# Module 1: Học sinh
# ---------------------------------------------------------------------------
async def _attach_class_names(db: AsyncSession, students: list[Student]) -> list[StudentOut]:
    if not students:
        return []
    ids = [s.id for s in students]
    rows = (
        await db.execute(
            select(ClassEnrollment.student_id, SchoolClass.name)
            .join(SchoolClass, SchoolClass.id == ClassEnrollment.class_id)
            .where(ClassEnrollment.student_id.in_(ids), ClassEnrollment.status == "active")
        )
    ).all()
    class_map: dict[uuid.UUID, list[str]] = {}
    for sid, cname in rows:
        class_map.setdefault(sid, []).append(cname)

    result: list[StudentOut] = []
    for s in students:
        dto = StudentOut.model_validate(s)
        dto.class_names = class_map.get(s.id, [])
        result.append(dto)
    return result


@router.get("/students", response_model=list[StudentOut])
async def list_students(
    search: str | None = None,
    class_id: uuid.UUID | None = None,
    current_user: CurrentUserContext = Depends(require_permissions("students:read")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Student).where(Student.deleted_at.is_(None)).order_by(Student.student_code)

    # Scope filtering for parents & students
    if current_user.has_any_role("student") or current_user.kid_mode_student_id:
        target_id = current_user.kid_mode_student_id or current_user.student_id
        stmt = stmt.where(Student.id == target_id)
    elif current_user.has_any_role("parent") and not current_user.has_any_role("admin_bgh", "academic_affairs"):
        stmt = stmt.join(ParentStudentLink, ParentStudentLink.student_id == Student.id).where(
            ParentStudentLink.parent_id == current_user.parent_id
        )
    elif class_id is not None:
        stmt = stmt.join(ClassEnrollment, ClassEnrollment.student_id == Student.id).where(
            ClassEnrollment.class_id == class_id, ClassEnrollment.status == "active"
        )

    if search:
        like = f"%{search.strip()}%"
        stmt = stmt.where((Student.full_name.ilike(like)) | (Student.student_code.ilike(like)))

    rows = (await db.execute(stmt)).scalars().all()
    return await _attach_class_names(db, rows)


@router.post("/students", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
async def create_student(
    payload: StudentCreate,
    request: Request,
    actor: CurrentUserContext = Depends(require_permissions("students:write")),
    db: AsyncSession = Depends(get_db),
):
    exists = (
        await db.execute(select(Student).where(Student.student_code == payload.student_code))
    ).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=409, detail="Mã học sinh đã tồn tại.")

    student_role = (await db.execute(select(Role).where(Role.code == "student"))).scalar_one_or_none()
    user = User(username=f"hs_{payload.student_code.lower()}", full_name=payload.full_name, is_active=True)
    db.add(user)
    await db.flush()
    if student_role:
        db.add(UserRole(user_id=user.id, role_id=student_role.id))

    _, qr_hash = generate_student_qr_token()
    student = Student(
        user_id=user.id,
        student_code=payload.student_code,
        full_name=payload.full_name,
        dob=payload.dob,
        gender=payload.gender,
        national_id=payload.national_id,
        qr_login_token_hash=qr_hash,
        boarding_enrolled=payload.boarding_enrolled,
        address=payload.address,
        notes=payload.notes,
        created_by=actor.user_id,
    )
    db.add(student)
    await db.flush()

    if payload.class_id:
        db.add(ClassEnrollment(class_id=payload.class_id, student_id=student.id, status="active"))

    await log_audit_event(
        db,
        actor_user_id=actor.user_id,
        actor_role=",".join(actor.roles),
        action="student.create",
        entity_type="student",
        entity_id=student.id,
        after_data={"student_code": student.student_code, "full_name": student.full_name},
        request=request,
    )
    await db.commit()
    await db.refresh(student)
    return (await _attach_class_names(db, [student]))[0]


@router.get("/students/{student_id}", response_model=StudentOut)
async def get_student(
    student_id: uuid.UUID,
    current_user: CurrentUserContext = Depends(require_permissions("students:read")),
    db: AsyncSession = Depends(get_db),
):
    await assert_student_access(db, current_user, student_id)
    student = (
        await db.execute(select(Student).where(Student.id == student_id, Student.deleted_at.is_(None)))
    ).scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy học sinh.")
    return (await _attach_class_names(db, [student]))[0]


@router.patch("/students/{student_id}", response_model=StudentOut)
async def update_student(
    student_id: uuid.UUID,
    payload: StudentUpdate,
    actor: CurrentUserContext = Depends(require_permissions("students:write")),
    db: AsyncSession = Depends(get_db),
):
    student = (
        await db.execute(select(Student).where(Student.id == student_id, Student.deleted_at.is_(None)))
    ).scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy học sinh.")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(student, field, value)
    await db.commit()
    await db.refresh(student)
    return (await _attach_class_names(db, [student]))[0]


@router.delete("/students/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_student(
    student_id: uuid.UUID,
    actor: CurrentUserContext = Depends(require_permissions("students:write")),
    db: AsyncSession = Depends(get_db),
):
    student = (
        await db.execute(select(Student).where(Student.id == student_id, Student.deleted_at.is_(None)))
    ).scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy học sinh.")
    student.deleted_at = utcnow()
    student.status = "inactive"
    await log_audit_event(
        db,
        actor_user_id=actor.user_id,
        action="student.soft_delete",
        entity_type="student",
        entity_id=student.id,
    )
    await db.commit()


@router.post("/students/import-excel")
async def import_students_excel(
    file: UploadFile = File(...),
    actor: CurrentUserContext = Depends(require_permissions("students:write")),
    db: AsyncSession = Depends(get_db),
):
    raw = await file.read()
    return await import_students_from_excel(db, raw, actor)


@router.post("/students/{student_id}/rotate-qr")
async def rotate_student_qr(
    student_id: uuid.UUID,
    actor: CurrentUserContext = Depends(require_permissions("students:write")),
    db: AsyncSession = Depends(get_db),
):
    student = (
        await db.execute(select(Student).where(Student.id == student_id, Student.deleted_at.is_(None)))
    ).scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy học sinh.")

    raw_token, token_hash = generate_student_qr_token()
    student.qr_login_token_hash = token_hash
    student.qr_token_version += 1
    await log_audit_event(
        db,
        actor_user_id=actor.user_id,
        action="student.rotate_qr",
        entity_type="student",
        entity_id=student.id,
        after_data={"qr_token_version": student.qr_token_version},
    )
    await db.commit()
    return {
        "student_id": str(student.id),
        "student_code": student.student_code,
        "full_name": student.full_name,
        "qr_token": raw_token,
        "qr_token_version": student.qr_token_version,
        "qr_image_data_url": build_qr_png_data_url(raw_token),
    }


@router.post("/students/{student_id}/parent-invite")
async def create_parent_invite(
    student_id: uuid.UUID,
    actor: CurrentUserContext = Depends(require_permissions("parents:write")),
    db: AsyncSession = Depends(get_db),
):
    student = (
        await db.execute(select(Student).where(Student.id == student_id, Student.deleted_at.is_(None)))
    ).scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy học sinh.")

    code, code_hash = generate_invite_code()
    invite = ParentInviteCode(
        student_id=student.id,
        code_hash=code_hash,
        code_hint=f"{code[:3]}***",
        expires_at=utcnow() + timedelta(days=7),
    )
    db.add(invite)
    await db.commit()
    return {
        "student_id": str(student.id),
        "student_name": student.full_name,
        "invite_code": code,
        "expires_at": invite.expires_at,
    }


# ---------------------------------------------------------------------------
# Module 2 & 3: Giáo viên & Cán bộ nhân viên
# ---------------------------------------------------------------------------
@router.get("/staff", response_model=list[StaffOut])
@router.get("/teachers", response_model=list[StaffOut])
async def list_staff(
    staff_type: str | None = None,
    department: str | None = None,
    _: CurrentUserContext = Depends(require_permissions("teachers:read")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(StaffProfile).where(StaffProfile.deleted_at.is_(None)).order_by(StaffProfile.staff_code)
    if staff_type:
        stmt = stmt.where(StaffProfile.staff_type == staff_type)
    if department:
        stmt = stmt.where(StaffProfile.department == department)
    rows = (await db.execute(stmt)).scalars().all()
    return [StaffOut.model_validate(r) for r in rows]


@router.post("/staff", response_model=StaffOut, status_code=status.HTTP_201_CREATED)
@router.post("/teachers", response_model=StaffOut, status_code=status.HTTP_201_CREATED)
async def create_staff(
    payload: StaffCreate,
    actor: CurrentUserContext = Depends(require_permissions("staff:write")),
    db: AsyncSession = Depends(get_db),
):
    exists = (
        await db.execute(select(StaffProfile).where(StaffProfile.staff_code == payload.staff_code))
    ).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=409, detail="Mã nhân sự đã tồn tại.")

    username = payload.username or payload.staff_code.lower()
    user = User(
        username=username,
        email=payload.email,
        full_name=payload.full_name,
        phone=payload.phone,
        password_hash=hash_password(payload.password or "School@2026"),
        is_active=True,
    )
    db.add(user)
    await db.flush()

    default_role = payload.role_code or (
        "homeroom_teacher" if payload.staff_type == "teacher" else "administration"
    )
    role = (await db.execute(select(Role).where(Role.code == default_role))).scalar_one_or_none()
    if role:
        db.add(UserRole(user_id=user.id, role_id=role.id))

    staff = StaffProfile(
        user_id=user.id,
        staff_code=payload.staff_code,
        full_name=payload.full_name,
        staff_type=payload.staff_type,
        department=payload.department,
        subject_specialty=payload.subject_specialty,
        department_group=payload.department_group,
        phone=payload.phone,
        email=payload.email,
        created_by=actor.user_id,
    )
    db.add(staff)
    await db.commit()
    await db.refresh(staff)
    return StaffOut.model_validate(staff)


@router.patch("/staff/{staff_id}", response_model=StaffOut)
async def update_staff(
    staff_id: uuid.UUID,
    payload: StaffUpdate,
    _: CurrentUserContext = Depends(require_permissions("staff:write")),
    db: AsyncSession = Depends(get_db),
):
    staff = (
        await db.execute(select(StaffProfile).where(StaffProfile.id == staff_id, StaffProfile.deleted_at.is_(None)))
    ).scalar_one_or_none()
    if not staff:
        raise HTTPException(status_code=404, detail="Không tìm thấy cán bộ/giáo viên.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(staff, field, value)
    await db.commit()
    await db.refresh(staff)
    return StaffOut.model_validate(staff)


# ---------------------------------------------------------------------------
# Module 4: Phụ huynh & Parental Consent
# ---------------------------------------------------------------------------
@router.get("/parents", response_model=list[ParentOut])
async def list_parents(
    _: CurrentUserContext = Depends(require_permissions("parents:read")),
    db: AsyncSession = Depends(get_db),
):
    parents = (
        await db.execute(select(ParentProfile).where(ParentProfile.deleted_at.is_(None)).order_by(ParentProfile.full_name))
    ).scalars().all()
    if not parents:
        return []
    pids = [p.id for p in parents]
    links = (
        await db.execute(
            select(ParentStudentLink.parent_id, Student.full_name)
            .join(Student, Student.id == ParentStudentLink.student_id)
            .where(ParentStudentLink.parent_id.in_(pids))
        )
    ).all()
    child_map: dict[uuid.UUID, list[str]] = {}
    for pid, sname in links:
        child_map.setdefault(pid, []).append(sname)

    return [
        ParentOut(
            id=p.id,
            user_id=p.user_id,
            full_name=p.full_name,
            phone=p.phone,
            email=p.email,
            occupation=p.occupation,
            has_pin=bool(p.kid_mode_pin_hash),
            children_names=child_map.get(p.id, []),
        )
        for p in parents
    ]


@router.post("/parents", response_model=ParentOut, status_code=status.HTTP_201_CREATED)
async def create_parent(
    payload: ParentCreate,
    actor: CurrentUserContext = Depends(require_permissions("parents:write")),
    db: AsyncSession = Depends(get_db),
):
    username = payload.username or (payload.phone or f"ph_{uuid.uuid4().hex[:8]}")
    user = User(
        username=username,
        email=payload.email,
        full_name=payload.full_name,
        phone=payload.phone,
        password_hash=hash_password(payload.password or "Phuhuynh@2026"),
        is_active=True,
    )
    db.add(user)
    await db.flush()
    role = (await db.execute(select(Role).where(Role.code == "parent"))).scalar_one_or_none()
    if role:
        db.add(UserRole(user_id=user.id, role_id=role.id))

    parent = ParentProfile(
        user_id=user.id,
        full_name=payload.full_name,
        phone=payload.phone,
        email=payload.email,
        occupation=payload.occupation,
        kid_mode_pin_hash=hash_pin(payload.kid_mode_pin) if payload.kid_mode_pin else hash_pin("1234"),
        created_by=actor.user_id,
    )
    db.add(parent)
    await db.commit()
    await db.refresh(parent)
    return ParentOut(
        id=parent.id,
        user_id=parent.user_id,
        full_name=parent.full_name,
        phone=parent.phone,
        email=parent.email,
        occupation=parent.occupation,
        has_pin=bool(parent.kid_mode_pin_hash),
        children_names=[],
    )


@router.post("/parents/claim-invite")
async def claim_parent_invite(
    payload: ClaimInviteRequest,
    current_user: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.parent_id:
        raise HTTPException(status_code=403, detail="Chỉ tài khoản Phụ huynh mới liên kết được mã mời.")

    code_hash = hash_token_sha256(payload.invite_code.strip().upper())
    invite = (
        await db.execute(select(ParentInviteCode).where(ParentInviteCode.code_hash == code_hash))
    ).scalar_one_or_none()
    if not invite or invite.used_at is not None or invite.expires_at < utcnow():
        raise HTTPException(status_code=400, detail="Mã mời không hợp lệ hoặc đã hết hạn.")

    existing = (
        await db.execute(
            select(ParentStudentLink).where(
                ParentStudentLink.parent_id == current_user.parent_id,
                ParentStudentLink.student_id == invite.student_id,
            )
        )
    ).scalar_one_or_none()
    if not existing:
        db.add(
            ParentStudentLink(
                parent_id=current_user.parent_id,
                student_id=invite.student_id,
                relationship_type=payload.relationship_type,
            )
        )
        db.add(
            ParentalConsent(
                student_id=invite.student_id,
                parent_id=current_user.parent_id,
                allow_camera_snapshot_storage=False,
                retention_days=30,
            )
        )

    invite.used_by_parent_id = current_user.parent_id
    invite.used_at = utcnow()
    await db.commit()
    return {"status": "linked", "student_id": str(invite.student_id)}


@router.get("/parents/consents/{student_id}", response_model=ParentalConsentOut)
async def get_parental_consent(
    student_id: uuid.UUID,
    current_user: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await assert_student_access(db, current_user, student_id)
    stmt = select(ParentalConsent).where(ParentalConsent.student_id == student_id)
    if current_user.parent_id:
        stmt = stmt.where(ParentalConsent.parent_id == current_user.parent_id)
    consent = (await db.execute(stmt.limit(1))).scalar_one_or_none()
    if consent is None:
        return ParentalConsentOut(
            student_id=student_id,
            allow_camera_snapshot_storage=False,
            retention_days=30,
            consented_at=None,
            revoked_at=None,
        )
    return ParentalConsentOut(
        student_id=consent.student_id,
        allow_camera_snapshot_storage=consent.allow_camera_snapshot_storage,
        retention_days=consent.retention_days,
        consented_at=consent.consented_at,
        revoked_at=consent.revoked_at,
    )


@router.put("/parents/consents/{student_id}", response_model=ParentalConsentOut)
async def update_parental_consent(
    student_id: uuid.UUID,
    payload: ParentalConsentUpdate,
    current_user: CurrentUserContext = Depends(require_permissions("consent:manage")),
    db: AsyncSession = Depends(get_db),
):
    await assert_student_access(db, current_user, student_id)
    if not current_user.parent_id:
        raise HTTPException(status_code=403, detail="Chỉ phụ huynh mới cập nhật được sự đồng ý.")

    consent = (
        await db.execute(
            select(ParentalConsent).where(
                ParentalConsent.student_id == student_id,
                ParentalConsent.parent_id == current_user.parent_id,
            )
        )
    ).scalar_one_or_none()
    if consent is None:
        consent = ParentalConsent(student_id=student_id, parent_id=current_user.parent_id)
        db.add(consent)

    consent.allow_camera_snapshot_storage = payload.allow_camera_snapshot_storage
    consent.retention_days = payload.retention_days
    if payload.allow_camera_snapshot_storage:
        consent.consented_at = utcnow()
        consent.revoked_at = None
    else:
        consent.revoked_at = utcnow()

    await db.commit()
    await db.refresh(consent)
    return ParentalConsentOut(
        student_id=consent.student_id,
        allow_camera_snapshot_storage=consent.allow_camera_snapshot_storage,
        retention_days=consent.retention_days,
        consented_at=consent.consented_at,
        revoked_at=consent.revoked_at,
    )
