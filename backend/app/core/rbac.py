from dataclasses import dataclass
from typing import Any, Callable
import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_jwt_token
from app.db.session import get_db

bearer_scheme = HTTPBearer(auto_error=False)


# Comprehensive Permission catalog covering all 24 official modules
PERMISSION_CATALOG: list[tuple[str, str, str]] = [
    # IAM & Admin
    ("rbac:manage", "iam", "Quản trị vai trò, phân quyền & nhật ký Audit"),
    ("audit:read", "iam", "Xem nhật ký Audit bất biến"),
    # Mod 1-5: Students, Teachers, Staff, Parents, Classes
    ("students:read", "mod_1_5", "Xem danh sách & hồ sơ học sinh"),
    ("students:write", "mod_1_5", "Tạo/sửa/import học sinh & xoay thẻ QR"),
    ("teachers:read", "mod_1_5", "Xem danh sách giáo viên"),
    ("teachers:write", "mod_1_5", "Quản lý hồ sơ giáo viên"),
    ("staff:read", "mod_1_5", "Xem danh sách cán bộ, nhân viên"),
    ("staff:write", "mod_1_5", "Quản lý hồ sơ cán bộ, nhân viên"),
    ("parents:read", "mod_1_5", "Xem danh sách phụ huynh"),
    ("parents:write", "mod_1_5", "Quản lý phụ huynh & mã mời liên kết"),
    ("classes:read", "mod_1_5", "Xem năm học & lớp học"),
    ("classes:write", "mod_1_5", "Quản lý năm học, lớp học & phân công GV"),
    ("consent:manage", "mod_1_5", "Quản lý quyền lưu trữ ảnh Camera của con"),
    # Mod 6 & 26: Curriculum, Activities, Lesson Plans
    ("curriculum:read", "mod_6_26", "Xem khung chương trình SGK & bài tập"),
    ("curriculum:write", "mod_6_26", "Tạo/sửa bài tập tương tác & giao bài"),
    ("curriculum:approve", "mod_6_26", "Duyệt nội dung học liệu cấp trường/tổ"),
    ("learning:play", "mod_6_26", "Làm bài tập tương tác & Camera AI"),
    ("lesson_plans:read", "mod_6_26", "Xem giáo án Công văn 2345"),
    ("lesson_plans:write", "mod_6_26", "Soạn giáo án & dùng AI Copilot"),
    ("lesson_plans:review", "mod_6_26", "Duyệt/trả lại giáo án của tổ chuyên môn"),
    # Mod 13 & 14: Attendance & Behavior
    ("attendance:read", "mod_13_14", "Xem dữ liệu điểm danh"),
    ("attendance:write", "mod_13_14", "Chấm điểm danh QR/1 chạm"),
    ("attendance:leave_request", "mod_13_14", "Gửi đơn xin nghỉ phép cho con"),
    ("behavior:read", "mod_13_14", "Xem sao khen thưởng & hạnh kiểm"),
    ("behavior:write", "mod_13_14", "Ghi nhận khen thưởng/nhắc nhở hành vi"),
    # Mod 23 & 24: TT27 Gradebook, Reports, BKT Plans
    ("grades:read", "mod_23_24", "Xem sổ điểm Thông tư 27"),
    ("grades:write", "mod_23_24", "Nhập đánh giá/điểm Thông tư 27"),
    ("grades:lock", "mod_23_24", "Khóa sổ điểm & duyệt học bạ"),
    ("study_plans:read", "mod_23_24", "Xem kế hoạch học tập BKT & bản tin 30s"),
    ("study_plans:approve", "mod_23_24", "Sinh & duyệt hàng loạt kế hoạch học tập BKT"),
    ("reports:read", "mod_23_24", "Xem báo cáo tiến bộ & cảnh báo sớm"),
    ("reports:export", "mod_23_24", "Xuất học bạ/báo cáo PDF & Excel"),
    # AI Quota & Lab
    ("ai:use_vision", "ai", "Sử dụng nhận diện ONNX & chấm vở AI"),
    ("ai:use_copilot", "ai", "Sử dụng AI Copilot soạn giáo án/bài tập"),
    ("ai:admin", "ai", "Quản trị hạn mức Quota & Cache AI"),
    # Mod 7, 10, 11, 12, 18, 21, 25: School Ops
    ("admissions:read", "mod_ops", "Xem hồ sơ tuyển sinh"),
    ("admissions:write", "mod_ops", "Quản lý đợt tuyển sinh & duyệt trúng tuyển"),
    ("tasks:read", "mod_ops", "Xem công việc nội bộ"),
    ("tasks:write", "mod_ops", "Giao việc & cập nhật tiến độ"),
    ("timetable:read", "mod_ops", "Xem thời khóa biểu & lịch trường"),
    ("timetable:write", "mod_ops", "Xếp thời khóa biểu & lịch công tác"),
    ("events:read", "mod_ops", "Xem sự kiện trường/lớp"),
    ("events:write", "mod_ops", "Tạo sự kiện & điểm danh sự kiện"),
    ("events:consent", "mod_ops", "Xác nhận cho con tham gia sự kiện"),
    ("surveys:read", "mod_ops", "Xem khảo sát"),
    ("surveys:write", "mod_ops", "Tạo khảo sát & xem thống kê"),
    ("surveys:respond", "mod_ops", "Trả lời phiếu khảo sát"),
    ("clubs:read", "mod_ops", "Xem danh sách câu lạc bộ ngoại khóa"),
    ("clubs:write", "mod_ops", "Mở CLB & điểm danh CLB"),
    ("clubs:enroll", "mod_ops", "Đăng ký CLB cho học sinh"),
    ("timesheets:read", "mod_ops", "Xem bảng công & tiết dạy"),
    ("timesheets:write", "mod_ops", "Chấm công & ghi nhận tiết dạy"),
    ("timesheets:manage", "mod_ops", "Tổng hợp bảng công & xuất bảng lương tiết dạy"),
    # Mod 15 & 22: Notifications, Chat, Tickets, News
    ("notifications:read", "mod_comm", "Xem thông báo"),
    ("notifications:broadcast", "mod_comm", "Gửi thông báo toàn trường/lớp"),
    ("chat:use", "mod_comm", "Nhắn tin realtime GVCN–PH"),
    ("tickets:read", "mod_comm", "Xem phiếu hỗ trợ"),
    ("tickets:create", "mod_comm", "Gửi phiếu hỗ trợ"),
    ("tickets:resolve", "mod_comm", "Xử lý phiếu hỗ trợ"),
    ("news:read", "mod_comm", "Đọc bản tin trường/lớp"),
    ("news:write", "mod_comm", "Đăng bài & kiểm duyệt bình luận"),
    # Mod 9 & 16: Meals & Medical
    ("menus:read", "mod_campus", "Xem thực đơn bán trú"),
    ("menus:write", "mod_campus", "Lập thực đơn & xem cảnh báo dị ứng"),
    ("medical:read", "mod_campus", "Xem hồ sơ y tế & nhật ký phòng y tế"),
    ("medical:write", "mod_campus", "Quản lý hồ sơ sức khỏe & ghi nhận khám y tế"),
    # Mod 19 & 20: Orders & Inventory
    ("orders:read", "mod_supply", "Xem đơn đặt đồng phục/sách"),
    ("orders:create", "mod_supply", "Đặt mua đồng phục, SGK, học cụ"),
    ("orders:approve", "mod_supply", "Phê duyệt đơn đặt hàng"),
    ("inventory:read", "mod_supply", "Xem tồn kho & cảnh báo hết hàng"),
    ("inventory:write", "mod_supply", "Tạo phiếu nhập/xuất kho bất biến"),
]

ALL_PERMISSION_CODES = [code for code, _, _ in PERMISSION_CATALOG]

ROLE_DEFINITIONS: dict[str, dict[str, Any]] = {
    "admin_bgh": {
        "name": "BGH / Quản trị hệ thống",
        "description": "Ban Giám hiệu và Quản trị viên toàn trường",
        "permissions": ALL_PERMISSION_CODES,
    },
    "head_of_dept": {
        "name": "Tổ trưởng chuyên môn",
        "description": "Duyệt giáo án CV 2345, xem thống kê tổ chuyên môn",
        "permissions": [
            "students:read", "teachers:read", "staff:read", "classes:read",
            "curriculum:read", "curriculum:write", "curriculum:approve",
            "lesson_plans:read", "lesson_plans:write", "lesson_plans:review",
            "attendance:read", "behavior:read", "grades:read", "study_plans:read",
            "reports:read", "ai:use_copilot", "tasks:read", "tasks:write",
            "timetable:read", "events:read", "surveys:read", "surveys:respond",
            "clubs:read", "timesheets:read", "timesheets:write",
            "notifications:read", "notifications:broadcast", "chat:use",
            "news:read", "news:write",
        ],
    },
    "homeroom_teacher": {
        "name": "Giáo viên chủ nhiệm",
        "description": "Quản lý lớp chủ nhiệm, điểm danh, sổ điểm TT27, duyệt kế hoạch BKT, chat PH",
        "permissions": [
            "students:read", "students:write", "parents:read", "classes:read",
            "curriculum:read", "curriculum:write", "lesson_plans:read", "lesson_plans:write",
            "attendance:read", "attendance:write", "behavior:read", "behavior:write",
            "grades:read", "grades:write", "study_plans:read", "study_plans:approve",
            "reports:read", "reports:export", "ai:use_copilot",
            "tasks:read", "tasks:write", "timetable:read", "events:read",
            "surveys:read", "surveys:respond", "clubs:read",
            "timesheets:read", "timesheets:write",
            "notifications:read", "notifications:broadcast", "chat:use",
            "tickets:read", "news:read", "news:write",
            "menus:read", "medical:read", "orders:read",
        ],
    },
    "subject_teacher": {
        "name": "Giáo viên bộ môn",
        "description": "Soạn bài, giao bài môn dạy, nhập điểm môn dạy, điểm danh tiết dạy",
        "permissions": [
            "students:read", "classes:read",
            "curriculum:read", "curriculum:write", "lesson_plans:read", "lesson_plans:write",
            "attendance:read", "attendance:write", "behavior:read", "behavior:write",
            "grades:read", "grades:write", "reports:read", "ai:use_copilot",
            "tasks:read", "tasks:write", "timetable:read", "events:read",
            "surveys:read", "surveys:respond", "clubs:read",
            "timesheets:read", "timesheets:write",
            "notifications:read", "chat:use", "news:read",
        ],
    },
    "academic_affairs": {
        "name": "Giáo vụ",
        "description": "Tuyển sinh, xếp thời khóa biểu, khóa sổ điểm & học bạ, sự kiện",
        "permissions": [
            "students:read", "students:write", "teachers:read", "parents:read", "parents:write",
            "classes:read", "classes:write", "attendance:read", "behavior:read",
            "grades:read", "grades:lock", "reports:read", "reports:export",
            "admissions:read", "admissions:write", "tasks:read", "tasks:write",
            "timetable:read", "timetable:write", "events:read", "events:write",
            "surveys:read", "surveys:write", "clubs:read", "clubs:write",
            "notifications:read", "notifications:broadcast",
            "tickets:read", "tickets:resolve", "news:read", "news:write",
            "orders:read",
        ],
    },
    "administration": {
        "name": "Hành chính / Nhân sự",
        "description": "Tổng hợp chấm công & tiết dạy, xử lý đơn đặt hàng & ticket hành chính",
        "permissions": [
            "staff:read", "staff:write", "teachers:read", "classes:read",
            "attendance:read", "tasks:read", "tasks:write",
            "timetable:read", "events:read", "surveys:read", "surveys:write",
            "timesheets:read", "timesheets:write", "timesheets:manage",
            "notifications:read", "tickets:read", "tickets:resolve", "news:read",
            "orders:read", "orders:approve", "inventory:read",
        ],
    },
    "medical_staff": {
        "name": "Nhân viên Y tế",
        "description": "Quản lý hồ sơ sức khỏe, nhật ký phòng y tế & cảnh báo phụ huynh",
        "permissions": [
            "students:read", "parents:read", "classes:read", "attendance:read",
            "tasks:read", "tasks:write", "timesheets:read", "timesheets:write",
            "notifications:read", "tickets:read", "tickets:resolve", "news:read",
            "menus:read", "medical:read", "medical:write", "inventory:read",
        ],
    },
    "kitchen_warehouse": {
        "name": "Bếp bán trú / Thủ kho",
        "description": "Lập thực đơn, theo dõi cảnh báo dị ứng & quản lý nhập/xuất đa kho bất biến",
        "permissions": [
            "students:read", "attendance:read", "tasks:read", "tasks:write",
            "timesheets:read", "timesheets:write", "notifications:read", "news:read",
            "menus:read", "menus:write", "orders:read", "orders:approve",
            "inventory:read", "inventory:write",
        ],
    },
    "parent": {
        "name": "Phụ huynh",
        "description": "Theo dõi học tập con, xin nghỉ phép, chat GVCN, đặt đồng phục/sách, Kid Mode PIN",
        "permissions": [
            "students:read", "classes:read", "consent:manage",
            "curriculum:read", "attendance:read", "attendance:leave_request",
            "behavior:read", "grades:read", "study_plans:read", "reports:read",
            "timetable:read", "events:read", "events:consent",
            "surveys:read", "surveys:respond", "clubs:read", "clubs:enroll",
            "notifications:read", "chat:use", "tickets:read", "tickets:create", "news:read",
            "menus:read", "medical:read", "orders:read", "orders:create",
        ],
    },
    "student": {
        "name": "Học sinh (Kid Mode)",
        "description": "Làm bài học tương tác, Camera AI, Luyện đọc, xem huy hiệu & thực đơn vui",
        "permissions": [
            "students:read", "classes:read", "curriculum:read", "learning:play",
            "behavior:read", "study_plans:read", "ai:use_vision",
            "timetable:read", "clubs:read", "notifications:read", "news:read", "menus:read",
        ],
    },
}


@dataclass
class CurrentUserContext:
    user_id: uuid.UUID
    username: str
    full_name: str
    email: str | None
    roles: list[str]
    permissions: set[str]
    token_type: str = "access"
    student_id: uuid.UUID | None = None
    staff_id: uuid.UUID | None = None
    parent_id: uuid.UUID | None = None
    kid_mode_student_id: uuid.UUID | None = None

    def has_permission(self, code: str) -> bool:
        return "admin_bgh" in self.roles or code in self.permissions

    def has_any_role(self, *role_codes: str) -> bool:
        return any(r in self.roles for r in role_codes)


async def load_user_context(db: AsyncSession, payload: dict[str, Any]) -> CurrentUserContext:
    from app.modules.iam.models import User

    sub = payload.get("sub")
    if not sub:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token không hợp lệ.")

    try:
        user_uuid = uuid.UUID(str(sub))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token sai định dạng.") from exc

    stmt = select(User).where(User.id == user_uuid, User.deleted_at.is_(None))
    user = (await db.execute(stmt)).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tài khoản không tồn tại hoặc đã bị vô hiệu hóa.",
        )

    role_codes: list[str] = []
    perms: set[str] = set()
    for ur in user.user_roles:
        if ur.role:
            role_codes.append(ur.role.code)
            for rp in ur.role.role_permissions:
                if rp.permission:
                    perms.add(rp.permission.code)

    token_type = str(payload.get("type") or "access")
    kid_student_id: uuid.UUID | None = None
    if token_type == "kid_mode" and payload.get("kid_student_id"):
        try:
            kid_student_id = uuid.UUID(str(payload["kid_student_id"]))
            # In Kid Mode, restrict active permissions to student role permissions
            role_codes = ["student"]
            perms = set(ROLE_DEFINITIONS["student"]["permissions"])
        except ValueError:
            kid_student_id = None

    return CurrentUserContext(
        user_id=user.id,
        username=user.username,
        full_name=user.full_name,
        email=user.email,
        roles=role_codes,
        permissions=perms,
        token_type=token_type,
        student_id=user.student_profile.id if user.student_profile else kid_student_id,
        staff_id=user.staff_profile.id if user.staff_profile else None,
        parent_id=user.parent_profile.id if user.parent_profile else None,
        kid_mode_student_id=kid_student_id,
    )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> CurrentUserContext:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yêu cầu đăng nhập để tiếp tục.",
        )
    try:
        payload = decode_jwt_token(credentials.credentials)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Phiên đăng nhập hết hạn hoặc không hợp lệ.",
        ) from exc

    if payload.get("type") == "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Không thể dùng refresh token để gọi API.",
        )
    return await load_user_context(db, payload)


def require_permissions(*required: str) -> Callable:
    async def dependency(user: CurrentUserContext = Depends(get_current_user)) -> CurrentUserContext:
        if "admin_bgh" in user.roles:
            return user
        missing = [perm for perm in required if perm not in user.permissions]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Bạn không có quyền thực hiện thao tác này ({', '.join(missing)}).",
            )
        return user

    return dependency


async def assert_student_access(
    db: AsyncSession,
    user: CurrentUserContext,
    student_id: uuid.UUID,
) -> None:
    """Service-layer ownership check preventing horizontal privilege escalation."""
    if user.has_any_role("admin_bgh", "academic_affairs", "medical_staff", "head_of_dept"):
        return
    if user.student_id == student_id or user.kid_mode_student_id == student_id:
        return
    if user.parent_id is not None:
        from app.modules.iam.models import ParentStudentLink

        link = (
            await db.execute(
                select(ParentStudentLink).where(
                    ParentStudentLink.parent_id == user.parent_id,
                    ParentStudentLink.student_id == student_id,
                )
            )
        ).scalar_one_or_none()
        if link is not None:
            return
    if user.staff_id is not None:
        from app.modules.organization.models import (
            ClassEnrollment,
            ClassTeacherAssignment,
            SchoolClass,
        )

        # Teacher has access if student is enrolled in a class they teach or homeroom
        q = (
            select(ClassEnrollment.id)
            .join(SchoolClass, SchoolClass.id == ClassEnrollment.class_id)
            .outerjoin(
                ClassTeacherAssignment,
                ClassTeacherAssignment.class_id == SchoolClass.id,
            )
            .where(
                ClassEnrollment.student_id == student_id,
                ClassEnrollment.status == "active",
                (
                    (SchoolClass.homeroom_teacher_id == user.staff_id)
                    | (ClassTeacherAssignment.staff_id == user.staff_id)
                ),
            )
            .limit(1)
        )
        found = (await db.execute(q)).scalar_one_or_none()
        if found is not None:
            return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Không có quyền truy cập dữ liệu của học sinh này.",
    )


async def assert_class_access(
    db: AsyncSession,
    user: CurrentUserContext,
    class_id: uuid.UUID,
) -> None:
    if user.has_any_role("admin_bgh", "academic_affairs", "head_of_dept", "administration"):
        return
    if user.staff_id is not None:
        from app.modules.organization.models import ClassTeacherAssignment, SchoolClass

        q = (
            select(SchoolClass.id)
            .outerjoin(
                ClassTeacherAssignment,
                ClassTeacherAssignment.class_id == SchoolClass.id,
            )
            .where(
                SchoolClass.id == class_id,
                (
                    (SchoolClass.homeroom_teacher_id == user.staff_id)
                    | (ClassTeacherAssignment.staff_id == user.staff_id)
                ),
            )
            .limit(1)
        )
        if (await db.execute(q)).scalar_one_or_none() is not None:
            return
    if user.student_id is not None:
        from app.modules.organization.models import ClassEnrollment

        enr = (
            await db.execute(
                select(ClassEnrollment.id).where(
                    ClassEnrollment.class_id == class_id,
                    ClassEnrollment.student_id == user.student_id,
                    ClassEnrollment.status == "active",
                )
            )
        ).scalar_one_or_none()
        if enr is not None:
            return
    if user.parent_id is not None:
        from app.modules.iam.models import ParentStudentLink
        from app.modules.organization.models import ClassEnrollment

        enr = (
            await db.execute(
                select(ClassEnrollment.id)
                .join(ParentStudentLink, ParentStudentLink.student_id == ClassEnrollment.student_id)
                .where(
                    ClassEnrollment.class_id == class_id,
                    ParentStudentLink.parent_id == user.parent_id,
                    ClassEnrollment.status == "active",
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if enr is not None:
            return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Không có quyền truy cập lớp học này.",
    )
