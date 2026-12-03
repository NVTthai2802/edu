import base64
from datetime import date, datetime, timedelta, timezone
import io
import uuid

from fastapi import HTTPException, status
import openpyxl
import qrcode
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import log_audit_event
from app.core.config import get_settings
from app.core.rbac import ROLE_DEFINITIONS, CurrentUserContext
from app.core.security import (
    create_jwt_token,
    generate_invite_code,
    generate_student_qr_token,
    hash_password,
    hash_pin,
    hash_token_sha256,
    verify_password,
    verify_pin,
)
from app.db.base import utcnow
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
from app.modules.organization.models import AcademicYear, ClassEnrollment, SchoolClass


def build_qr_png_data_url(token: str) -> str:
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(token)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0f172a", back_color="#ffffff")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


async def serialize_user_summary(db: AsyncSession, user: User, *, kid_student_id: uuid.UUID | None = None) -> dict:
    role_codes: list[str] = []
    perms: set[str] = set()
    for ur in user.user_roles:
        if ur.role:
            role_codes.append(ur.role.code)
            for rp in ur.role.role_permissions:
                if rp.permission:
                    perms.add(rp.permission.code)

    if kid_student_id is not None:
        role_codes = ["student"]
        perms = set(ROLE_DEFINITIONS["student"]["permissions"])

    children: list[dict] = []
    if user.parent_profile and kid_student_id is None:
        stmt = (
            select(Student)
            .join(ParentStudentLink, ParentStudentLink.student_id == Student.id)
            .where(
                ParentStudentLink.parent_id == user.parent_profile.id,
                Student.deleted_at.is_(None),
            )
        )
        child_rows = (await db.execute(stmt)).scalars().all()
        children = [
            {
                "id": str(c.id),
                "student_code": c.student_code,
                "full_name": c.full_name,
            }
            for c in child_rows
        ]

    active_student = None
    if kid_student_id is not None:
        s = (await db.execute(select(Student).where(Student.id == kid_student_id))).scalar_one_or_none()
        if s:
            active_student = {"id": str(s.id), "student_code": s.student_code, "full_name": s.full_name}
    elif user.student_profile:
        active_student = {
            "id": str(user.student_profile.id),
            "student_code": user.student_profile.student_code,
            "full_name": user.student_profile.full_name,
        }

    return {
        "id": str(user.id),
        "username": user.username,
        "email": user.email,
        "full_name": active_student["full_name"] if kid_student_id and active_student else user.full_name,
        "roles": role_codes,
        "permissions": sorted(perms),
        "student_id": active_student["id"] if active_student else None,
        "staff_id": str(user.staff_profile.id) if user.staff_profile else None,
        "parent_id": str(user.parent_profile.id) if user.parent_profile else None,
        "kid_mode": kid_student_id is not None,
        "kid_mode_student": active_student if kid_student_id else None,
        "has_kid_pin": bool(user.parent_profile and user.parent_profile.kid_mode_pin_hash),
        "children": children,
    }


async def authenticate_password(db: AsyncSession, identifier: str, password: str) -> tuple[User, str, str]:
    stmt = select(User).where(
        ((User.email == identifier) | (User.username == identifier)),
        User.deleted_at.is_(None),
    )
    user = (await db.execute(stmt)).scalar_one_or_none()
    if user is None or not user.password_hash or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tên đăng nhập hoặc mật khẩu không chính xác.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản đã bị khóa. Vui lòng liên hệ BGH.",
        )

    user.last_login_at = utcnow()
    await db.commit()
    await db.refresh(user)

    access = create_jwt_token(str(user.id), token_type="access")
    refresh = create_jwt_token(str(user.id), token_type="refresh")
    return user, access, refresh


async def authenticate_student_qr(db: AsyncSession, raw_qr_token: str) -> tuple[User, str]:
    token_hash = hash_token_sha256(raw_qr_token.strip())
    student = (
        await db.execute(
            select(Student).where(
                Student.qr_login_token_hash == token_hash,
                Student.deleted_at.is_(None),
                Student.status == "active",
            )
        )
    ).scalar_one_or_none()

    if student is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Thẻ QR học sinh không hợp lệ hoặc đã bị thu hồi.",
        )

    # Ensure student has an associated User account
    user: User | None = None
    if student.user_id:
        user = (await db.execute(select(User).where(User.id == student.user_id))).scalar_one_or_none()

    if user is None:
        student_role = (await db.execute(select(Role).where(Role.code == "student"))).scalar_one_or_none()
        user = User(
            username=f"hs_{student.student_code.lower()}",
            full_name=student.full_name,
            is_active=True,
        )
        db.add(user)
        await db.flush()
        if student_role:
            db.add(UserRole(user_id=user.id, role_id=student_role.id))
        student.user_id = user.id

    user.last_login_at = utcnow()
    await db.commit()
    await db.refresh(user)

    access = create_jwt_token(
        str(user.id),
        token_type="student_qr",
        extra_claims={"student_id": str(student.id)},
    )
    return user, access


async def import_students_from_excel(
    db: AsyncSession,
    file_bytes: bytes,
    actor: CurrentUserContext,
) -> dict:
    try:
        wb = openpyxl.load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
        ws = wb.active
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Không đọc được file Excel: {exc}") from exc

    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return {"created": 0, "updated": 0, "errors": ["File Excel trống."]}

    headers = [str(h or "").strip().lower() for h in rows[0]]
    col_map = {h: idx for idx, h in enumerate(headers)}

    def get_val(row: tuple, *keys: str) -> str | None:
        for key in keys:
            if key in col_map and col_map[key] < len(row):
                val = row[col_map[key]]
                if val is not None and str(val).strip() != "":
                    return str(val).strip()
        return None

    # Preload current academic year classes
    current_year = (
        await db.execute(select(AcademicYear).where(AcademicYear.is_current.is_(True)))
    ).scalar_one_or_none()
    class_by_name: dict[str, SchoolClass] = {}
    if current_year:
        classes = (
            await db.execute(
                select(SchoolClass).where(
                    SchoolClass.academic_year_id == current_year.id,
                    SchoolClass.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        class_by_name = {c.name.upper(): c for c in classes}

    student_role = (await db.execute(select(Role).where(Role.code == "student"))).scalar_one_or_none()

    created = 0
    updated = 0
    errors: list[str] = []

    for row_idx, row in enumerate(rows[1:], start=2):
        code = get_val(row, "student_code", "ma_hs", "mã hs", "mã học sinh")
        full_name = get_val(row, "full_name", "ho_ten", "họ tên", "họ và tên")
        if not code or not full_name:
            if any(row):
                errors.append(f"Dòng {row_idx}: Thiếu mã học sinh hoặc họ tên.")
            continue

        gender = (get_val(row, "gender", "gioi_tinh", "giới tính") or "unknown").lower()
        if gender in {"nam", "male", "m"}:
            gender = "male"
        elif gender in {"nữ", "nu", "female", "f"}:
            gender = "female"
        else:
            gender = "unknown"

        dob_raw = None
        for key in ("dob", "ngay_sinh", "ngày sinh"):
            if key in col_map and col_map[key] < len(row) and row[col_map[key]] is not None:
                dob_raw = row[col_map[key]]
                break
        parsed_dob: date | None = None
        if isinstance(dob_raw, datetime):
            parsed_dob = dob_raw.date()
        elif isinstance(dob_raw, date):
            parsed_dob = dob_raw
        elif isinstance(dob_raw, str) and dob_raw.strip():
            for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
                try:
                    parsed_dob = datetime.strptime(dob_raw.strip(), fmt).date()
                    break
                except ValueError:
                    continue

        boarding_raw = (get_val(row, "boarding_enrolled", "ban_tru", "bán trú") or "true").lower()
        boarding = boarding_raw not in {"false", "0", "không", "khong", "no"}
        address = get_val(row, "address", "dia_chi", "địa chỉ")
        class_name = get_val(row, "class_name", "lop", "lớp")

        existing = (
            await db.execute(select(Student).where(Student.student_code == code))
        ).scalar_one_or_none()

        if existing:
            existing.full_name = full_name
            existing.gender = gender
            if parsed_dob:
                existing.dob = parsed_dob
            existing.boarding_enrolled = boarding
            if address:
                existing.address = address
            student = existing
            updated += 1
        else:
            _, qr_hash = generate_student_qr_token()
            user = User(
                username=f"hs_{code.lower()}",
                full_name=full_name,
                is_active=True,
            )
            db.add(user)
            await db.flush()
            if student_role:
                db.add(UserRole(user_id=user.id, role_id=student_role.id))

            student = Student(
                user_id=user.id,
                student_code=code,
                full_name=full_name,
                dob=parsed_dob,
                gender=gender,
                qr_login_token_hash=qr_hash,
                boarding_enrolled=boarding,
                address=address,
                created_by=actor.user_id,
            )
            db.add(student)
            await db.flush()
            created += 1

        if class_name and class_name.upper() in class_by_name:
            target_cls = class_by_name[class_name.upper()]
            enr = (
                await db.execute(
                    select(ClassEnrollment).where(
                        ClassEnrollment.class_id == target_cls.id,
                        ClassEnrollment.student_id == student.id,
                    )
                )
            ).scalar_one_or_none()
            if enr is None:
                db.add(ClassEnrollment(class_id=target_cls.id, student_id=student.id, status="active"))

    await log_audit_event(
        db,
        actor_user_id=actor.user_id,
        actor_role=",".join(actor.roles),
        action="students.import_excel",
        entity_type="student",
        after_data={"created": created, "updated": updated, "error_count": len(errors)},
    )
    await db.commit()
    return {"created": created, "updated": updated, "errors": errors}
