"""Idempotent database seed script for EduPrimary AI Platform (Wave 0 -> Wave 3)."""
import asyncio
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import PERMISSION_CATALOG, ROLE_DEFINITIONS
from app.core.security import hash_password, hash_pin, hash_token_sha256
from app.db.session import close_engine, get_session_factory
from app.modules.attendance_behavior.models import AttendanceRecord, BehaviorRecord
from app.modules.curriculum.models import (
    Activity,
    KnowledgeComponent,
    LessonKCMap,
    LessonPlan,
    Subject,
    Textbook,
    TextbookLesson,
)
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
from app.modules.learning.models import Assignment, GradingScheme, StudentMastery
from app.modules.orders_inventory.models import (
    InventoryItem,
    Order,
    OrderItem,
    StockMovement,
    Warehouse,
)
from app.modules.organization.models import (
    AcademicYear,
    ClassEnrollment,
    ClassTeacherAssignment,
    SchoolClass,
)
from app.modules.school_ops.admissions_models import AdmissionApplication, AdmissionCampaign
from app.modules.school_ops.hr_models import StaffTimesheet, TeachingPeriodLog
from app.modules.school_ops.timetable_models import SchoolCalendarEvent, TimetableSlot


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

    # 3. Demo Users & Staff Profiles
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


async def seed_phase1(db: AsyncSession, ctx0: dict) -> dict:
    # 1. Subjects
    subj_specs = [
        ("TOAN", "Toán", True),
        ("TIENG_VIET", "Tiếng Việt", True),
        ("TIENG_ANH", "Tiếng Anh", True),
        ("TNXH", "Tự nhiên & Xã hội", False),
        ("DAO_DUC", "Đạo đức", False),
    ]
    subj_by_code: dict[str, Subject] = {}
    for code, name, scored in subj_specs:
        s = (await db.execute(select(Subject).where(Subject.code == code))).scalar_one_or_none()
        if s is None:
            s = Subject(code=code, name=name, is_graded_with_score=scored)
            db.add(s)
            await db.flush()
        subj_by_code[code] = s

    # 2. Grading schemes (MOET_TT27 + CAM_FUTURE)
    for gcode, gname, gcfg in [
        ("MOET_TT27", "Thông tư 27/2020/TT-BGDĐT (MOET)", {"levels": ["T", "H", "C"], "scale": 10}),
        ("CAM_FUTURE", "Cambridge Primary (Mở rộng tương lai)", {"levels": ["A*", "A", "B", "C"], "scale": 100}),
    ]:
        gs = (await db.execute(select(GradingScheme).where(GradingScheme.code == gcode))).scalar_one_or_none()
        if gs is None:
            db.add(GradingScheme(code=gcode, name=gname, config_json=gcfg, is_active=(gcode == "MOET_TT27")))

    # 3. 3 Textbook Series mapped for Grade 1 & Grade 3
    books_meta = [
        ("kntt", "Kết nối tri thức với cuộc sống", "NXB Giáo dục Việt Nam"),
        ("canh_dieu", "Cánh Diều", "NXB ĐHSP & VEPIC"),
        ("chan_troi", "Chân trời sáng tạo", "NXB Giáo dục Việt Nam"),
    ]
    kntt_toan_3 = None
    kntt_tv_3 = None
    for bcode, btitle, pub in books_meta:
        for grade in (1, 3):
            for scode in ("TOAN", "TIENG_VIET"):
                subj = subj_by_code[scode]
                tb = (
                    await db.execute(
                        select(Textbook).where(
                            Textbook.code == bcode,
                            Textbook.grade_level == grade,
                            Textbook.subject_id == subj.id,
                        )
                    )
                ).scalar_one_or_none()
                if tb is None:
                    tb = Textbook(
                        code=bcode,
                        title=f"{subj.name} {grade} ({btitle})",
                        publisher=pub,
                        grade_level=grade,
                        subject_id=subj.id,
                    )
                    db.add(tb)
                    await db.flush()
                if bcode == "kntt" and grade == 3 and scode == "TOAN":
                    kntt_toan_3 = tb
                if bcode == "kntt" and grade == 3 and scode == "TIENG_VIET":
                    kntt_tv_3 = tb

    # 4. Knowledge Components (YCCĐ CT GDPT 2018)
    kc_specs = [
        ("TOAN_3_ADD_SUB", "TOAN", 3, "Cộng, trừ có nhớ trong phạm vi 1000"),
        ("TOAN_3_MUL_6", "TOAN", 3, "Bảng nhân 6 và chia hết, chia có dư"),
        ("TOAN_3_GEOMETRY", "TOAN", 3, "Nhận biết hình học phẳng & góc vuông"),
        ("TOAN_1_COUNT_10", "TOAN", 1, "Đếm số và phép cộng trong phạm vi 10"),
        ("TV_3_READING", "TIENG_VIET", 3, "Đọc hiểu và đọc thành tiếng đoạn văn ngắn"),
        ("TV_3_SPELLING", "TIENG_VIET", 3, "Phân biệt chính tả (dấu hỏi/ngã, s/x)"),
    ]
    kc_by_code: dict[str, KnowledgeComponent] = {}
    for kcode, scode, grade, title in kc_specs:
        kc = (await db.execute(select(KnowledgeComponent).where(KnowledgeComponent.code == kcode))).scalar_one_or_none()
        if kc is None:
            kc = KnowledgeComponent(
                subject_id=subj_by_code[scode].id,
                grade_level=grade,
                code=kcode,
                title=title,
                description=f"YCCĐ Chương trình GDPT 2018 — {title}",
            )
            db.add(kc)
            await db.flush()
        kc_by_code[kcode] = kc

    # 5. KNTT Grade 3 Sample Lessons
    lesson_math = None
    lesson_tv = None
    if kntt_toan_3:
        lesson_math = (
            await db.execute(
                select(TextbookLesson).where(
                    TextbookLesson.textbook_id == kntt_toan_3.id, TextbookLesson.lesson_number == 12
                )
            )
        ).scalar_one_or_none()
        if lesson_math is None:
            lesson_math = TextbookLesson(
                textbook_id=kntt_toan_3.id,
                unit_number=2,
                lesson_number=12,
                title="Bảng nhân 6 & Phép cộng trừ có nhớ",
                objectives_summary="Thuộc bảng nhân 6, vận dụng cộng trừ có nhớ và nhận biết hình học cơ bản.",
            )
            db.add(lesson_math)
            await db.flush()
            for kc_code in ("TOAN_3_ADD_SUB", "TOAN_3_MUL_6", "TOAN_3_GEOMETRY"):
                db.add(LessonKCMap(textbook_lesson_id=lesson_math.id, kc_id=kc_by_code[kc_code].id))

    if kntt_tv_3:
        lesson_tv = (
            await db.execute(
                select(TextbookLesson).where(
                    TextbookLesson.textbook_id == kntt_tv_3.id, TextbookLesson.lesson_number == 5
                )
            )
        ).scalar_one_or_none()
        if lesson_tv is None:
            lesson_tv = TextbookLesson(
                textbook_id=kntt_tv_3.id,
                unit_number=1,
                lesson_number=5,
                title="Ngày khai trường — Luyện đọc & Chính tả",
                objectives_summary="Đọc trôi chảy đoạn văn ngắn, phát âm đúng thanh hỏi/ngã.",
            )
            db.add(lesson_tv)
            await db.flush()
            for kc_code in ("TV_3_READING", "TV_3_SPELLING"):
                db.add(LessonKCMap(textbook_lesson_id=lesson_tv.id, kc_id=kc_by_code[kc_code].id))

    # 6. All 8 Interactive JSON Templates as Published Activities
    existing_acts = (await db.execute(select(Activity))).scalars().all()
    if not existing_acts:
        act_specs = [
            (
                kc_by_code["TOAN_3_MUL_6"].id,
                lesson_math.id if lesson_math else None,
                "Trắc nghiệm: Bảng nhân 6",
                "multiple_choice",
                {
                    "question": "Mỗi hộp có 6 bút chì màu. Hỏi 7 hộp như thế có tất cả bao nhiêu bút chì màu?",
                    "options": [
                        {"id": "a", "text": "42 bút chì", "is_correct": True, "error_code": "correct"},
                        {"id": "b", "text": "36 bút chì", "is_correct": False, "error_code": "mul_table_off_by_one"},
                        {"id": "c", "text": "48 bút chì", "is_correct": False, "error_code": "mul_table_off_by_one"},
                        {"id": "d", "text": "13 bút chì", "is_correct": False, "error_code": "confused_add_for_mul"},
                    ],
                },
            ),
            (
                kc_by_code["TOAN_3_ADD_SUB"].id,
                lesson_math.id if lesson_math else None,
                "Đặt tính từng bước: 247 + 138",
                "math_step_solver",
                {
                    "expression": "247 + 138",
                    "left": 247,
                    "right": 138,
                    "operator": "+",
                    "answer": 385,
                    "steps": [
                        {"prompt": "Bước 1 — Hàng đơn vị: 7 + 8 bằng mấy?", "expected": 15},
                        {"prompt": "Bước 2 — Viết 5 nhớ 1, hàng chục: 4 + 3 + 1 bằng mấy?", "expected": 8},
                        {"prompt": "Bước 3 — Kết quả cuối cùng 247 + 138 =", "expected": 385, "error_code": "forgot_carry"},
                    ],
                },
            ),
            (
                kc_by_code["TV_3_SPELLING"].id,
                lesson_tv.id if lesson_tv else None,
                "Kéo thả phân loại: Thanh Hỏi / Thanh Ngã",
                "drag_drop_classify",
                {
                    "prompt": "Hãy xếp các từ sau vào đúng nhóm dấu Hỏi (?) hoặc dấu Ngã (~)",
                    "buckets": [
                        {"id": "hoi", "label": "Thanh Hỏi (?)"},
                        {"id": "nga", "label": "Thanh Ngã (~)"},
                    ],
                    "items": [
                        {"id": "i1", "text": "quyển vở", "bucket_id": "hoi"},
                        {"id": "i2", "text": "ngã tư", "bucket_id": "nga"},
                        {"id": "i3", "text": "bài giảng", "bucket_id": "hoi"},
                        {"id": "i4", "text": "suy nghĩ", "bucket_id": "nga"},
                    ],
                },
            ),
            (
                kc_by_code["TOAN_3_MUL_6"].id,
                lesson_math.id if lesson_math else None,
                "Điền số còn thiếu trong dãy đếm cách 6",
                "fill_blank_sequence",
                {
                    "prompt": "Điền các số thích hợp vào dãy số đếm thêm 6:",
                    "sequence": ["6", "12", "__", "24", "__", "36"],
                    "answers": ["18", "30"],
                    "error_code": "skip_counting_error",
                },
            ),
            (
                kc_by_code["TOAN_1_COUNT_10"].id,
                lesson_math.id if lesson_math else None,
                "Camera AI: Giơ ngón tay đếm phép tính 3 + 4",
                "camera_hand_count",
                {
                    "prompt": "3 + 4 bằng mấy? Bé hãy giơ đúng số ngón tay trước Camera (hoặc bấm số)!",
                    "target_number": 7,
                },
            ),
            (
                kc_by_code["TOAN_3_GEOMETRY"].id,
                lesson_math.id if lesson_math else None,
                "Camera AI AirDraw: Vẽ Hình tròn trên không",
                "camera_air_draw",
                {
                    "prompt": "Dùng ngón trỏ vẽ một Hình tròn trên không hoặc trên bảng đen rồi bấm chấm ONNX!",
                    "model_key": "shape",
                    "target_label": "Hinh tron",
                    "display_label": "Hình tròn",
                },
            ),
            (
                kc_by_code["TV_3_READING"].id,
                lesson_tv.id if lesson_tv else None,
                "Luyện đọc thành tiếng: Buổi sáng em đi học",
                "reading_aloud",
                {
                    "prompt": "Bé hãy bấm micro và đọc to rõ câu sau:",
                    "reference_text": "Buổi sáng em đi học cùng các bạn trong lớp rất vui vẻ",
                },
            ),
            (
                kc_by_code["TOAN_3_ADD_SUB"].id,
                lesson_math.id if lesson_math else None,
                "Chụp vở bài tập đặt tính: 47 + 28",
                "notebook_snapshot",
                {
                    "prompt": "Em hãy làm phép tính 47 + 28 ra vở giấy rồi đưa vào khung chụp để cô AI kiểm tra!",
                    "expected_expression": "47 + 28",
                },
            ),
        ]
        created_acts = []
        for kc_id, l_id, title, ttype, payload_json in act_specs:
            a = Activity(
                kc_id=kc_id,
                textbook_lesson_id=l_id,
                title=title,
                template_type=ttype,
                difficulty_level=1,
                payload_json=payload_json,
                status="published",
                created_by_ai=False,
            )
            db.add(a)
            created_acts.append(a)
        await db.flush()

        # Sample Assignment for 3A1
        db.add(
            Assignment(
                class_id=ctx0["classes"]["3A1"].id,
                teacher_id=ctx0["staff"]["GV001"].id,
                title="Bài tập tuần 1 — Kết nối tri thức Lớp 3",
                description="Hoàn thành 4 hoạt động tương tác Toán & Tiếng Việt.",
                activity_ids_json=[str(a.id) for a in created_acts[:6]],
                status="active",
            )
        )

    # 7. Sample Lesson Plan CV 2345 (pending_review for Tổ trưởng demo)
    existing_lp = (await db.execute(select(LessonPlan))).scalars().first()
    if existing_lp is None:
        db.add(
            LessonPlan(
                teacher_id=ctx0["staff"]["GV001"].id,
                textbook_lesson_id=lesson_math.id if lesson_math else None,
                title="Giáo án CV 2345: Bảng nhân 6 (Lớp 3A1)",
                cv2345_sections_json={
                    "title": "Giáo án CV 2345: Bảng nhân 6",
                    "yeu_cau_can_dat": "Học sinh thuộc bảng nhân 6 và vận dụng giải toán thực tế.",
                    "do_dung_day_hoc": "SGK Kết nối tri thức Toán 3, thẻ số, Camera AI.",
                    "hoat_dong": [
                        {"ten": "1. Khởi động", "muc_tieu": "Ôn bảng nhân 5", "cach_tien_hanh": "Trò chơi Camera đếm ngón tay."},
                        {"ten": "2. Khám phá", "muc_tieu": "Lập bảng nhân 6", "cach_tien_hanh": "Thảo luận nhóm đôi."},
                        {"ten": "3. Luyện tập", "muc_tieu": "Làm bài tập 1-3", "cach_tien_hanh": "Thực hành trên máy."},
                        {"ten": "4. Vận dụng", "muc_tieu": "Giao bài về nhà", "cach_tien_hanh": "Luyện trên Kid Mode."},
                    ],
                },
                ai_generated=True,
                review_status="pending_review",
            )
        )

    # 8. Sample Timetable for 3A1 & School Calendar
    existing_tt = (await db.execute(select(TimetableSlot))).scalars().first()
    if existing_tt is None:
        cls_3a1 = ctx0["classes"]["3A1"]
        gvcn = ctx0["staff"]["GV001"]
        gvbm = ctx0["staff"]["GV002"]
        slots = [
            (2, 1, "TOAN", gvcn.id),
            (2, 2, "TIENG_VIET", gvcn.id),
            (2, 3, "TIENG_ANH", gvbm.id),
            (3, 1, "TOAN", gvcn.id),
            (3, 2, "TNXH", gvcn.id),
            (4, 1, "TIENG_VIET", gvcn.id),
            (4, 2, "TIENG_ANH", gvbm.id),
            (5, 1, "TOAN", gvcn.id),
            (6, 1, "DAO_DUC", gvcn.id),
        ]
        for dow, period, scode, tid in slots:
            db.add(
                TimetableSlot(
                    class_id=cls_3a1.id,
                    subject_id=subj_by_code[scode].id,
                    teacher_id=tid,
                    day_of_week=dow,
                    period_number=period,
                    room_name="P.301",
                )
            )
        db.add(
            SchoolCalendarEvent(
                academic_year_id=ctx0["academic_year"].id,
                title="Kiểm tra giữa học kỳ I (Khối 1–5)",
                event_type="periodic_exam",
                start_at=datetime.now(timezone.utc) + timedelta(days=14),
                end_at=datetime.now(timezone.utc) + timedelta(days=16),
                target_scope="school",
                description="Kiểm tra định kỳ môn Toán & Tiếng Việt theo Thông tư 27.",
            )
        )

    # 9. Initial Mastery & Behavior Stars for 3A1 students so BKT & Digest work immediately
    existing_m = (await db.execute(select(StudentMastery))).scalars().first()
    if existing_m is None:
        hs1 = ctx0["students"]["HS001"]
        hs2 = ctx0["students"]["HS002"]
        hs4 = ctx0["students"]["HS004"]
        hs5 = ctx0["students"]["HS005"]
        db.add_all(
            [
                StudentMastery(student_id=hs1.id, kc_id=kc_by_code["TOAN_3_MUL_6"].id, p_mastery=0.86, attempts_count=4, consecutive_correct=3, tt27_level="T", top_error_codes_json={}),
                StudentMastery(student_id=hs1.id, kc_id=kc_by_code["TOAN_3_ADD_SUB"].id, p_mastery=0.58, attempts_count=3, consecutive_correct=0, tt27_level="H", top_error_codes_json={"forgot_carry": 2}),
                StudentMastery(student_id=hs2.id, kc_id=kc_by_code["TOAN_3_ADD_SUB"].id, p_mastery=0.41, attempts_count=3, consecutive_correct=0, tt27_level="C", top_error_codes_json={"forgot_carry": 2}),
                StudentMastery(student_id=hs4.id, kc_id=kc_by_code["TOAN_3_MUL_6"].id, p_mastery=0.91, attempts_count=5, consecutive_correct=4, tt27_level="T", top_error_codes_json={}),
                StudentMastery(student_id=hs5.id, kc_id=kc_by_code["TV_3_READING"].id, p_mastery=0.72, attempts_count=2, consecutive_correct=1, tt27_level="H", top_error_codes_json={}),
            ]
        )
        db.add(
            BehaviorRecord(
                student_id=hs1.id,
                class_id=ctx0["classes"]["3A1"].id,
                record_type="star_reward",
                quality_tag="cham_chi",
                points=5,
                title="Học tốt và tích cực phát biểu tuần 1",
            )
        )
        db.add(
            AttendanceRecord(
                student_id=hs1.id,
                class_id=ctx0["classes"]["3A1"].id,
                attendance_date=date.today(),
                session="morning",
                status="present",
                check_in_method="one_tap",
                meal_registered=True,
            )
        )

    await db.commit()
    return {
        "subjects": subj_by_code,
        "kcs": kc_by_code,
    }


async def seed_phase2(db: AsyncSession, ctx0: dict) -> None:
    from app.modules.campus_services.models import (
        HealthCampaign,
        MealMenu,
        MealMenuItem,
        StudentHealthProfile,
    )
    from app.modules.communication.models import (
        Conversation,
        ConversationParticipant,
        Message,
        NewsPost,
        Survey,
    )
    from app.modules.school_ops.models import Club, InternalTask, SchoolEvent

    today = date.today()
    menu = (await db.execute(select(MealMenu).where(MealMenu.menu_date == today))).scalar_one_or_none()
    if menu is None:
        menu = MealMenu(
            menu_date=today,
            week_label="Tuần 1",
            title=f"Thực đơn bán trú ngày {today.strftime('%d/%m/%Y')}",
            status="published",
            nutrition_summary_json={"total_calories_kcal": 1150, "dishes_count": 3},
        )
        db.add(menu)
        await db.flush()
        db.add_all(
            [
                MealMenuItem(
                    menu_id=menu.id,
                    meal_slot="breakfast",
                    dish_name="Cháo thịt bằm cà rốt",
                    calories_kcal=320,
                    ingredients="Gạo tẻ, thịt nạc vai, cà rốt",
                    allergen_tags=[],
                ),
                MealMenuItem(
                    menu_id=menu.id,
                    meal_slot="lunch",
                    dish_name="Tôm rim lạc (đậu phộng) & Canh bí xanh",
                    calories_kcal=580,
                    ingredients="Tôm tươi, đậu phộng rang, bí xanh",
                    allergen_tags=["đậu phộng", "tôm"],
                ),
                MealMenuItem(
                    menu_id=menu.id,
                    meal_slot="snack",
                    dish_name="Sữa chua hoa quả",
                    calories_kcal=250,
                    ingredients="Sữa chua ít đường, xoài",
                    allergen_tags=["sữa"],
                ),
            ]
        )

    hs1 = ctx0["students"]["HS001"]
    hp1 = (
        await db.execute(select(StudentHealthProfile).where(StudentHealthProfile.student_id == hs1.id))
    ).scalar_one_or_none()
    if hp1 is None:
        db.add(
            StudentHealthProfile(
                student_id=hs1.id,
                height_cm=131.5,
                weight_kg=28.0,
                blood_type="O+",
                allergies_json=["đậu phộng"],
                chronic_conditions="Không",
                emergency_contact_name="Nguyễn Văn Minh",
                emergency_contact_phone="0912345678",
                last_checkup_at=today,
            )
        )

    existing_camp = (await db.execute(select(HealthCampaign))).scalars().first()
    if existing_camp is None:
        db.add(
            HealthCampaign(
                academic_year_id=ctx0["academic_year"].id,
                title="Khám sức khỏe tổng quát Đầu năm học 2026–2027",
                campaign_type="periodic_checkup",
                scheduled_date=today + timedelta(days=10),
                notes="Đo chiều cao, cân nặng, thị lực và răng hàm mặt toàn trường.",
            )
        )

    # Conversation between GVCN 3A1 and Parent 1
    existing_conv = (await db.execute(select(Conversation))).scalars().first()
    if existing_conv is None:
        gvcn = ctx0["staff"]["GV001"]
        parent = ctx0["parent"]
        conv = Conversation(
            class_id=ctx0["classes"]["3A1"].id,
            title="Trao đổi GVCN 3A1 — Phụ huynh Nguyễn Minh An",
            conversation_type="parent_teacher",
        )
        db.add(conv)
        await db.flush()
        db.add(ConversationParticipant(conversation_id=conv.id, user_id=gvcn.user_id))
        db.add(ConversationParticipant(conversation_id=conv.id, user_id=parent.user_id))
        db.add(
            Message(
                conversation_id=conv.id,
                sender_user_id=gvcn.user_id,
                body="Chào phụ huynh bé Minh An, tuần này con học rất tiến bộ môn Toán!",
            )
        )

    # News post & Survey
    existing_news = (await db.execute(select(NewsPost))).scalars().first()
    if existing_news is None:
        admin_sp = ctx0["staff"]["BGH001"]
        db.add(
            NewsPost(
                title="Thông báo Khai giảng & Triển khai Học bạ điện tử",
                summary="Nhà trường chính thức áp dụng Sổ liên lạc điện tử và AI hỗ trợ học tập.",
                content="Kính gửi Quý phụ huynh, năm học mới 2026–2027 nhà trường triển khai hệ thống EduPrimary AI giúp phụ huynh theo dõi điểm danh, thực đơn bán trú và lộ trình ôn tập của con hằng tuần.",
                scope="school",
                author_user_id=admin_sp.user_id,
            )
        )

    existing_survey = (await db.execute(select(Survey))).scalars().first()
    if existing_survey is None:
        db.add(
            Survey(
                title="Khảo sát Chất lượng Bữa ăn Bán trú Tháng 9",
                description="Ý kiến đánh giá của Quý phụ huynh giúp bếp ăn cải thiện thực đơn cho học sinh.",
                target_audience="parents",
                questions_json=[
                    {
                        "id": "q1",
                        "prompt": "Phụ huynh đánh giá mức độ hài lòng về thực đơn bán trú hiện tại?",
                        "options": ["Rất hài lòng", "Hài lòng", "Cần cải thiện"],
                    },
                    {
                        "id": "q2",
                        "prompt": "Bé thích món nào nhất trong tuần?",
                        "options": ["Cơm thịt/cá", "Món nước (phở/bún)", "Hoa quả & sữa"],
                    },
                ],
                status="active",
            )
        )

    # Clubs, Event, Task
    existing_clubs = (await db.execute(select(Club))).scalars().first()
    if existing_clubs is None:
        gvbm = ctx0["staff"]["GV002"]
        for cname, cat, sched in [
            ("CLB Cờ vua Tiểu học", "the_thao", "Thứ 3 & Thứ 5 (16:15 - 17:15)"),
            ("CLB Robotics & Lập trình Scratch", "stem", "Thứ 4 (16:15 - 17:30)"),
            ("CLB Mỹ thuật sáng tạo", "nghe_thuat", "Thứ 6 (16:15 - 17:15)"),
            ("CLB Bóng đá nhí", "the_thao", "Thứ 7 (08:30 - 10:00)"),
        ]:
            db.add(
                Club(
                    academic_year_id=ctx0["academic_year"].id,
                    name=cname,
                    category=cat,
                    coach_staff_id=gvbm.id,
                    schedule_text=sched,
                    max_capacity=25,
                )
            )

    existing_ev = (await db.execute(select(SchoolEvent))).scalars().first()
    if existing_ev is None:
        db.add(
            SchoolEvent(
                academic_year_id=ctx0["academic_year"].id,
                title="Tham quan Bảo tàng Dân tộc học (Khối 3)",
                description="Hoạt động trải nghiệm ngoại khóa môn Tự nhiên & Xã hội.",
                event_date=datetime.now(timezone.utc) + timedelta(days=20),
                location="Bảo tàng Dân tộc học, Hà Nội",
                requires_parent_consent=True,
                target_grade_levels_json=[3],
            )
        )

    existing_task = (await db.execute(select(InternalTask))).scalars().first()
    if existing_task is None:
        db.add(
            InternalTask(
                title="Hoàn thiện duyệt giáo án Tuần 2 Tổ Khối 3",
                description="Tổ trưởng kiểm tra đủ 4 hoạt động CV 2345 trước thứ Sáu.",
                assigned_by_user_id=ctx0["staff"]["BGH001"].user_id,
                assigned_to_user_id=ctx0["staff"]["GV000"].user_id,
                department="to_chuyen_mon",
                due_at=datetime.now(timezone.utc) + timedelta(days=5),
                progress_percent=40,
                status="in_progress",
            )
        )

    await db.commit()


async def seed_phase3(db: AsyncSession, ctx0: dict) -> None:
    # 1. Warehouses & Inventory Items + immutable StockMovement opening ledger
    existing_wh = (
        await db.execute(select(Warehouse).where(Warehouse.code == "KHO_DONGPHUC_SGK"))
    ).scalar_one_or_none()
    if existing_wh is None:
        bk = ctx0["staff"]["BK001"]
        yt = ctx0["staff"]["YT001"]
        wh_kitchen = Warehouse(
            code="KHO_BEP",
            name="Kho Bếp ăn Bán trú",
            warehouse_type="kitchen",
            manager_staff_id=bk.id,
        )
        wh_uniform = Warehouse(
            code="KHO_DONGPHUC_SGK",
            name="Kho Đồng phục, SGK & Học cụ",
            warehouse_type="uniform_books",
            manager_staff_id=bk.id,
        )
        wh_med = Warehouse(
            code="KHO_YTE",
            name="Kho Vật tư Y tế học đường",
            warehouse_type="medical_supplies",
            manager_staff_id=yt.id,
        )
        db.add_all([wh_kitchen, wh_uniform, wh_med])
        await db.flush()

        seed_items = [
            (wh_uniform.id, "DP_AO_3", "Áo đồng phục Tiểu học (Size M)", "uniform", "chiếc", 10, 145000, True, 25),
            (wh_uniform.id, "SGK_KNTT_3", "Bộ SGK Kết nối tri thức Lớp 3", "books", "bộ", 10, 240000, True, 20),
            (wh_uniform.id, "VO_OL_10", "Lốc 10 vở ô li Tiểu học 96 trang", "supplies", "lốc", 20, 85000, True, 60),
            (wh_kitchen.id, "GAO_ST25", "Gạo ST25 Bếp ăn Bán trú", "food", "kg", 50, 32000, False, 200),
            (wh_med.id, "BANG_CA_NHAN", "Hộp băng gạc y tế vô trùng", "medical", "hộp", 15, 45000, False, 10),
        ]
        items_by_sku: dict[str, InventoryItem] = {}
        for wh_id, sku, name, cat, unit, min_lvl, price, orderable, init_qty in seed_items:
            it = InventoryItem(
                warehouse_id=wh_id,
                sku=sku,
                name=name,
                category=cat,
                unit=unit,
                min_stock_level=min_lvl,
                unit_price_vnd=price,
                is_orderable=orderable,
            )
            db.add(it)
            await db.flush()
            items_by_sku[sku] = it
            db.add(
                StockMovement(
                    warehouse_id=wh_id,
                    item_id=it.id,
                    movement_type="in",
                    quantity=init_qty,
                    unit_cost_vnd=price,
                    reason="Tồn đầu kỳ khởi tạo hệ thống",
                    created_by_user_id=bk.user_id,
                )
            )

        existing_order = (await db.execute(select(Order))).scalars().first()
        if existing_order is None:
            hs1 = ctx0["students"]["HS001"]
            parent = ctx0["parent"]
            ao = items_by_sku["DP_AO_3"]
            ord_row = Order(
                order_code="ORD-SEED001",
                student_id=hs1.id,
                placed_by_user_id=parent.user_id,
                order_type="uniform",
                status="pending",
                notes="Đăng ký thêm áo đồng phục đầu năm học",
            )
            db.add(ord_row)
            await db.flush()
            db.add(
                OrderItem(
                    order_id=ord_row.id,
                    inventory_item_id=ao.id,
                    quantity=1,
                    size_or_variant="Size M",
                    unit_price_vnd=ao.unit_price_vnd,
                )
            )

    # 2. Grade 1 Admission Campaign + 2 Applications
    existing_camp = (await db.execute(select(AdmissionCampaign))).scalars().first()
    if existing_camp is None:
        camp = AdmissionCampaign(
            academic_year_id=ctx0["academic_year"].id,
            title="Tuyển sinh Lớp 1 Năm học 2026–2027",
            target_grade_level=1,
            quota=120,
            opens_at=date(2026, 4, 1),
            closes_at=date(2026, 7, 15),
            status="open",
        )
        db.add(camp)
        await db.flush()
        db.add_all(
            [
                AdmissionApplication(
                    campaign_id=camp.id,
                    applicant_name="Trần Gia Hưng",
                    dob=date(2020, 3, 18),
                    gender="male",
                    parent_name="Trần Văn Nam",
                    parent_phone="0912345678",
                    parent_email="nam.tran@example.com",
                    application_type="grade_1",
                    status="submitted",
                ),
                AdmissionApplication(
                    campaign_id=camp.id,
                    applicant_name="Lê Thảo Vy",
                    dob=date(2020, 6, 22),
                    gender="female",
                    parent_name="Lê Thị Hương",
                    parent_phone="0987654321",
                    parent_email="huong.le@example.com",
                    application_type="grade_1",
                    exam_room="P.101",
                    exam_seat=1,
                    exam_score=9.5,
                    status="passed",
                ),
            ]
        )

    # 3. StaffTimesheet & TeachingPeriodLog sample entries
    existing_ts = (await db.execute(select(StaffTimesheet))).scalars().first()
    if existing_ts is None:
        today = date.today()
        now_utc = datetime.now(timezone.utc)
        for code in ("GV001", "GV002", "BK001", "CB001"):
            st = ctx0["staff"][code]
            db.add(
                StaffTimesheet(
                    staff_id=st.id,
                    work_date=today,
                    check_in_at=now_utc - timedelta(hours=3),
                    status="present",
                    note="Chấm công đầu ngày",
                )
            )
        slots = (await db.execute(select(TimetableSlot))).scalars().all()
        first_day_of_month = date(today.year, today.month, 1)
        for offset in range(7):
            d = first_day_of_month + timedelta(days=offset)
            if d.weekday() <= 5:
                dow = d.weekday() + 2
                for s in slots:
                    if s.day_of_week == dow:
                        db.add(
                            TeachingPeriodLog(
                                teacher_id=s.teacher_id,
                                class_id=s.class_id,
                                subject_id=s.subject_id,
                                timetable_slot_id=s.id,
                                taught_date=d,
                                periods_count=1,
                                status="taught",
                                note="Đồng bộ khởi tạo TKB Mod 11",
                            )
                        )

    await db.commit()


async def run_seed() -> None:
    factory = get_session_factory()
    async with factory() as session:
        ctx0 = await seed_phase0(session)
        await seed_phase1(session, ctx0)
        await seed_phase2(session, ctx0)
        await seed_phase3(session, ctx0)
    await close_engine()


if __name__ == "__main__":
    asyncio.run(run_seed())
    print("Seed completed successfully.")
