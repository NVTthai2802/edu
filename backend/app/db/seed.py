"""Idempotent database seed script for EduPrimary AI Platform (Wave 0 -> Wave 3)."""
import asyncio
from datetime import date
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import PERMISSION_CATALOG, ROLE_DEFINITIONS
from app.core.security import hash_password, hash_pin, hash_token_sha256
from app.db.session import close_engine, get_session_factory
from app.modules.iam.models import (
    ParentalConsent,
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
from app.modules.organization.models import (
    AcademicYear,
    ClassEnrollment,
    ClassTeacherAssignment,
    SchoolClass,
)


async def seed_phase0(db: AsyncSession) -> dict:
    # 1. Permissions
    perm_by_code: dict[str, Permission] = {}
    existing_perms = (await db.execute(select(Permission))).scalars().all()
    for p in existing_perms:
        perm_by_code[p.code] = p

    for code, module_group, desc in PERMISSION_CATALOG:
        if code not in perm_by_code:
            p = Permission(code=code, module_group=module_group, description=desc)
            db.add(p)
            perm_by_code[code] = p
    await db.flush()

    # 2. Roles & RolePermissions
    role_by_code: dict[str, Role] = {}
    for role_code, meta in ROLE_DEFINITIONS.items():
        role = (await db.execute(select(Role).where(Role.code == role_code))).scalar_one_or_none()
        if role is None:
            role = Role(code=role_code, name=meta["name"], description=meta["description"], is_system=True)
            db.add(role)
            await db.flush()
        role_by_code[role_code] = role

        existing_rp_ids = {
            rp.permission_id
            for rp in (
                await db.execute(select(RolePermission).where(RolePermission.role_id == role.id))
            ).scalars().all()
        }
        for perm_code in meta["permissions"]:
            perm = perm_by_code.get(perm_code)
            if perm and perm.id not in existing_rp_ids:
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))
    await db.flush()

    async def ensure_user(
        *,
        username: str,
        email: str | None,
        full_name: str,
        password: str,
        role_code: str,
        phone: str | None = None,
    ) -> User:
        user = (await db.execute(select(User).where(User.username == username))).scalar_one_or_none()
        if user is None:
            user = User(
                username=username,
                email=email,
                full_name=full_name,
                password_hash=hash_password(password),
                phone=phone,
                is_active=True,
            )
            db.add(user)
            await db.flush()
            role = role_by_code[role_code]
            db.add(UserRole(user_id=user.id, role_id=role.id))
        return user

    # 3. Demo Users & Staff Profiles across all roles
    staff_specs = [
        ("admin", "admin@truongtieuhoc.edu.vn", "Nguyễn Hiệu Trưởng", "admin_bgh", "BGH001", "staff", "bgh", None, "Ban Giám hiệu"),
        ("totruong", "totruong@truongtieuhoc.edu.vn", "Trần Thị Lan (Tổ trưởng)", "head_of_dept", "GV000", "teacher", "to_chuyen_mon", "Toán & Tiếng Việt", "Tổ Khối 3"),
        ("gvcn3a1", "gvcn3a1@truongtieuhoc.edu.vn", "Lê Thu Hà (GVCN 3A1)", "homeroom_teacher", "GV001", "teacher", "to_chuyen_mon", "Giáo dục Tiểu học", "Tổ Khối 3"),
        ("gvbm", "gvbm@truongtieuhoc.edu.vn", "Phạm Minh Tuấn (GV Tiếng Anh)", "subject_teacher", "GV002", "teacher", "to_chuyen_mon", "Tiếng Anh", "Tổ Bộ môn"),
        ("giaovu", "giaovu@truongtieuhoc.edu.vn", "Đỗ Hoàng Yến (Giáo vụ)", "academic_affairs", "CB001", "staff", "giao_vu", None, "Phòng Giáo vụ"),
        ("hanhchinh", "hanhchinh@truongtieuhoc.edu.vn", "Vũ Quốc Bảo (Hành chính)", "administration", "CB002", "staff", "hanh_chinh", None, "Phòng Hành chính"),
        ("yte", "yte@truongtieuhoc.edu.vn", "BS. Nguyễn Ngọc Mai (Y tế)", "medical_staff", "YT001", "staff", "y_te", None, "Phòng Y tế"),
        ("bepkho", "bepkho@truongtieuhoc.edu.vn", "Trần Văn Hùng (Bếp/Thủ kho)", "kitchen_warehouse", "BK001", "staff", "bep_kho", None, "Tổ Bếp & Kho"),
    ]
    staff_by_code: dict[str, StaffProfile] = {}
    for uname, email, fname, rcode, scode, stype, dept, subj, dgroup in staff_specs:
        user = await ensure_user(
            username=uname, email=email, full_name=fname, password="School@2026", role_code=rcode
        )
        sp = (await db.execute(select(StaffProfile).where(StaffProfile.staff_code == scode))).scalar_one_or_none()
        if sp is None:
            sp = StaffProfile(
                user_id=user.id,
                staff_code=scode,
                full_name=fname,
                staff_type=stype,
                department=dept,
                subject_specialty=subj,
                department_group=dgroup,
                email=email,
            )
            db.add(sp)
            await db.flush()
        staff_by_code[scode] = sp

    # 4. Academic Year & Classes (1A1..5A1)
    year = (await db.execute(select(AcademicYear).where(AcademicYear.name == "2026-2027"))).scalar_one_or_none()
    if year is None:
        year = AcademicYear(
            name="2026-2027",
            start_date=date(2026, 9, 5),
            end_date=date(2027, 5, 31),
            is_current=True,
        )
        db.add(year)
        await db.flush()

    class_by_name: dict[str, SchoolClass] = {}
    gvcn_3a1 = staff_by_code["GV001"]
    gv_to_truong = staff_by_code["GV000"]
    for grade, cname, room, h_teacher in [
        (1, "1A1", "P.101", None),
        (2, "2A1", "P.201", None),
        (3, "3A1", "P.301", gvcn_3a1.id),
        (4, "4A1", "P.401", gv_to_truong.id),
        (5, "5A1", "P.501", None),
    ]:
        cls = (
            await db.execute(
                select(SchoolClass).where(
                    SchoolClass.academic_year_id == year.id, SchoolClass.name == cname
                )
            )
        ).scalar_one_or_none()
        if cls is None:
            cls = SchoolClass(
                academic_year_id=year.id,
                grade_level=grade,
                name=cname,
                class_type="homeroom",
                homeroom_teacher_id=h_teacher,
                room_name=room,
                capacity=36,
            )
            db.add(cls)
            await db.flush()
            if h_teacher:
                db.add(
                    ClassTeacherAssignment(
                        class_id=cls.id,
                        staff_id=h_teacher,
                        subject_name="Chủ nhiệm",
                        role_type="homeroom",
                    )
                )
        class_by_name[cname] = cls

    # Assign subject teacher to 3A1
    gvbm = staff_by_code["GV002"]
    existing_sub = (
        await db.execute(
            select(ClassTeacherAssignment).where(
                ClassTeacherAssignment.class_id == class_by_name["3A1"].id,
                ClassTeacherAssignment.staff_id == gvbm.id,
            )
        )
    ).scalar_one_or_none()
    if existing_sub is None:
        db.add(
            ClassTeacherAssignment(
                class_id=class_by_name["3A1"].id,
                staff_id=gvbm.id,
                subject_name="Tiếng Anh",
                role_type="subject",
            )
        )

    # 5. Sample Students with known demo QR tokens
    student_specs = [
        ("HS001", "Nguyễn Minh An", date(2018, 4, 12), "male", "3A1", "DEMO_QR_MINHAN_3A1"),
        ("HS002", "Trần Gia Khánh", date(2018, 8, 25), "male", "3A1", "DEMO_QR_GIAKHANH_3A1"),
        ("HS003", "Lê Bảo Châu", date(2020, 2, 14), "female", "1A1", "DEMO_QR_BAOCHAU_1A1"),
        ("HS004", "Phạm Đức Anh", date(2018, 11, 3), "male", "3A1", "DEMO_QR_DUCANH_3A1"),
        ("HS005", "Hoàng Thảo Vy", date(2018, 6, 19), "female", "3A1", "DEMO_QR_THAOVY_3A1"),
    ]
    student_by_code: dict[str, Student] = {}
    for scode, fname, sdob, gender, cname, qr_raw in student_specs:
        st = (await db.execute(select(Student).where(Student.student_code == scode))).scalar_one_or_none()
        if st is None:
            s_user = await ensure_user(
                username=f"hs_{scode.lower()}",
                email=None,
                full_name=fname,
                password="Student@2026",
                role_code="student",
            )
            st = Student(
                user_id=s_user.id,
                student_code=scode,
                full_name=fname,
                dob=sdob,
                gender=gender,
                qr_login_token_hash=hash_token_sha256(qr_raw),
                boarding_enrolled=True,
                address="Hà Nội",
            )
            db.add(st)
            await db.flush()
            db.add(
                ClassEnrollment(
                    class_id=class_by_name[cname].id,
                    student_id=st.id,
                    status="active",
                )
            )
        student_by_code[scode] = st

    # 6. Demo Parent linked to HS001 & HS003 with Kid Mode PIN = 1234
    p_user = await ensure_user(
        username="phuhuynh1",
        email="phuhuynh1@truongtieuhoc.edu.vn",
        full_name="Nguyễn Văn Minh (Phụ huynh)",
        password="Phuhuynh@2026",
        role_code="parent",
        phone="0912345678",
    )
    parent = (await db.execute(select(ParentProfile).where(ParentProfile.user_id == p_user.id))).scalar_one_or_none()
    if parent is None:
        parent = ParentProfile(
            user_id=p_user.id,
            full_name="Nguyễn Văn Minh (Phụ huynh)",
            phone="0912345678",
            email="phuhuynh1@truongtieuhoc.edu.vn",
            occupation="Kỹ sư",
            kid_mode_pin_hash=hash_pin("1234"),
        )
        db.add(parent)
        await db.flush()

    for scode in ("HS001", "HS003"):
        st = student_by_code[scode]
        link = (
            await db.execute(
                select(ParentStudentLink).where(
                    ParentStudentLink.parent_id == parent.id,
                    ParentStudentLink.student_id == st.id,
                )
            )
        ).scalar_one_or_none()
        if link is None:
            db.add(ParentStudentLink(parent_id=parent.id, student_id=st.id, relationship_type="father"))
            db.add(
                ParentalConsent(
                    student_id=st.id,
                    parent_id=parent.id,
                    allow_camera_snapshot_storage=False,
                    retention_days=30,
                )
            )

    await db.commit()
    return {
        "academic_year": year,
        "classes": class_by_name,
        "staff": staff_by_code,
        "students": student_by_code,
        "parent": parent,
    }


async def run_seed() -> None:
    factory = get_session_factory()
    async with factory() as session:
        await seed_phase0(session)
    await close_engine()


if __name__ == "__main__":
    asyncio.run(run_seed())
    print("Seed completed successfully.")
