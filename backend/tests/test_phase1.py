import base64
from datetime import date
import io

from PIL import Image
import pytest

from app.modules.ai.vision.math_verifier import verify_arithmetic_solution
from tests.conftest import login_as


def _sample_webp_b64() -> str:
    img = Image.new("RGB", (320, 240), (255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="WEBP")
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def test_deterministic_math_verifier_unit():
    # Correct addition
    ok = verify_arithmetic_solution({"left": 47, "right": 28, "operator": "+", "student_answer": 75})
    assert ok["is_correct"] is True
    assert ok["error_code"] == "correct"

    # Forgot carry (47 + 28 = 65 instead of 75)
    fc = verify_arithmetic_solution({"left": 47, "right": 28, "operator": "+", "student_answer": 65})
    assert fc["is_correct"] is False
    assert fc["error_code"] == "forgot_carry"

    # Forgot borrow (52 - 17 = 45 instead of 35)
    fb = verify_arithmetic_solution({"left": 52, "right": 17, "operator": "-", "student_answer": 45})
    assert fb["is_correct"] is False
    assert fb["error_code"] == "forgot_borrow"

    # Remainder >= divisor (17 / 5 = 2 dư 7)
    rem = verify_arithmetic_solution(
        {"left": 17, "right": 5, "operator": "/", "student_answer": 2, "student_remainder": 7}
    )
    assert rem["is_correct"] is False
    assert rem["error_code"] == "remainder_ge_divisor"


@pytest.mark.asyncio
async def test_curriculum_tree_8_templates_and_bkt_realtime_update(client):
    teacher_token = await login_as(client, "gvcn3a1@truongtieuhoc.edu.vn", "School@2026")
    t_headers = {"Authorization": f"Bearer {teacher_token}"}

    tree_resp = await client.get("/api/v1/curriculum/tree?book=kntt&grade=3", headers=t_headers)
    assert tree_resp.status_code == 200
    assert len(tree_resp.json()["textbooks"]) >= 2

    acts_resp = await client.get("/api/v1/activities", headers=t_headers)
    assert acts_resp.status_code == 200
    templates = {a["template_type"] for a in acts_resp.json()}
    assert {
        "multiple_choice",
        "math_step_solver",
        "drag_drop_classify",
        "fill_blank_sequence",
        "camera_hand_count",
        "camera_air_draw",
        "reading_aloud",
        "notebook_snapshot",
    }.issubset(templates)

    # Student logs in via QR & submits an attempt, updating BKT mastery in real time
    qr_resp = await client.post("/api/v1/auth/qr-student-login", json={"qr_token": "DEMO_QR_MINHAN_3A1"})
    assert qr_resp.status_code == 200
    s_token = qr_resp.json()["access_token"]
    s_headers = {"Authorization": f"Bearer {s_token}"}

    mc_act = next(a for a in acts_resp.json() if a["template_type"] == "multiple_choice")
    att_resp = await client.post(
        "/api/v1/attempts",
        headers=s_headers,
        json={
            "activity_id": mc_act["id"],
            "score": 100,
            "max_score": 100,
            "response_time_ms": 4200,
            "hints_used": 0,
            "error_code": "correct",
            "input_mode": "touch",
        },
    )
    assert att_resp.status_code == 201, att_resp.text
    assert att_resp.json()["p_mastery"] > 0.50
    assert att_resp.json()["tt27_level"] in {"T", "H", "C"}


@pytest.mark.asyncio
async def test_bkt_class_plans_batch_approve_and_30s_digest(client):
    teacher_token = await login_as(client, "gvcn3a1@truongtieuhoc.edu.vn", "School@2026")
    t_headers = {"Authorization": f"Bearer {teacher_token}"}

    classes = (await client.get("/api/v1/classes", headers=t_headers)).json()
    cls_3a1 = next(c for c in classes if c["name"] == "3A1")

    gen_resp = await client.post(
        "/api/v1/ai/adaptive/generate-class-plans",
        headers=t_headers,
        json={"class_id": cls_3a1["id"]},
    )
    assert gen_resp.status_code == 200, gen_resp.text
    gen_data = gen_resp.json()
    assert gen_data["generated"] >= 1
    assert gen_data["latency_ms"] < 2000  # Fast deterministic tier 1
    plan_ids = [p["plan_id"] for p in gen_data["plans"]]

    # Teacher batch approves & dispatches notifications to parents
    app_resp = await client.post(
        "/api/v1/study-plans/batch-approve",
        headers=t_headers,
        json={"study_plan_ids": plan_ids, "send_notifications": True},
    )
    assert app_resp.status_code == 200
    assert app_resp.json()["approved_count"] == len(plan_ids)

    # Parent reads 30s digest & notification
    p_token = await login_as(client, "phuhuynh1@truongtieuhoc.edu.vn", "Phuhuynh@2026")
    p_headers = {"Authorization": f"Bearer {p_token}"}
    me = (await client.get("/api/v1/auth/me", headers=p_headers)).json()
    child_id = me["children"][0]["id"]

    digest_resp = await client.get(f"/api/v1/reports/student/{child_id}/parent-digest", headers=p_headers)
    assert digest_resp.status_code == 200
    assert "Bản tin 30s" in digest_resp.json()["digest_text"]


@pytest.mark.asyncio
async def test_ai_copilot_cache_hit_and_cv2345_review_workflow(client):
    teacher_token = await login_as(client, "gvcn3a1@truongtieuhoc.edu.vn", "School@2026")
    head_token = await login_as(client, "totruong@truongtieuhoc.edu.vn", "School@2026")
    t_headers = {"Authorization": f"Bearer {teacher_token}"}
    h_headers = {"Authorization": f"Bearer {head_token}"}

    import uuid
    payload = {
        "title": "Bài: Phép nhân trong phạm vi 1000",
        "source_text": "Mục tiêu giúp học sinh thực hiện phép nhân số có hai chữ số với số có một chữ số.",
        "file_sha256": f"demo_sha256_{uuid.uuid4().hex[:10]}",
    }
    job1 = (await client.post("/api/v1/ai/jobs/generate-lesson-plan", headers=t_headers, json=payload)).json()
    assert job1["status"] == "completed"
    assert job1["result"]["cache_hit"] is False
    lp_id = job1["result"]["lesson_plan_id"]
    assert lp_id is not None

    # Second identical call hits cache (0 API call!)
    job2 = (await client.post("/api/v1/ai/jobs/generate-lesson-plan", headers=t_headers, json=payload)).json()
    assert job2["status"] == "completed"
    assert job2["result"]["cache_hit"] is True

    # Teacher submits for review -> Tổ trưởng approves
    sub_resp = await client.post(f"/api/v1/lesson-plans/{lp_id}/submit-review", headers=t_headers)
    assert sub_resp.status_code == 200
    assert sub_resp.json()["review_status"] == "pending_review"

    rev_resp = await client.post(
        f"/api/v1/lesson-plans/{lp_id}/review",
        headers=h_headers,
        json={"decision": "approved", "review_notes": "Giáo án đạt chuẩn Công văn 2345."},
    )
    assert rev_resp.status_code == 200
    assert rev_resp.json()["review_status"] == "approved"


@pytest.mark.asyncio
async def test_notebook_consent_guard_attendance_tt27_and_pdf_excel_export(client):
    teacher_token = await login_as(client, "gvcn3a1@truongtieuhoc.edu.vn", "School@2026")
    parent_token = await login_as(client, "phuhuynh1@truongtieuhoc.edu.vn", "Phuhuynh@2026")
    admin_token = await login_as(client, "admin@truongtieuhoc.edu.vn", "School@2026")
    t_headers = {"Authorization": f"Bearer {teacher_token}"}
    p_headers = {"Authorization": f"Bearer {parent_token}"}
    a_headers = {"Authorization": f"Bearer {admin_token}"}

    me_p = (await client.get("/api/v1/auth/me", headers=p_headers)).json()
    child_id = me_p["children"][0]["id"]

    # Parental consent defaults to false -> notebook snapshot NOT stored on disk
    nb_resp = await client.post(
        "/api/v1/ai/vision/grade-notebook",
        headers=p_headers,
        json={"student_id": child_id, "image": _sample_webp_b64(), "expected_expression": "47 + 28"},
    )
    assert nb_resp.status_code == 200, nb_resp.text
    assert nb_resp.json()["snapshot_stored"] is False
    assert nb_resp.json()["verification"]["verified"] is True

    # Attendance batch: mark HS001 absent_unexcused -> parent receives notification & meal headcount decreases
    classes = (await client.get("/api/v1/classes", headers=t_headers)).json()
    cls_3a1 = next(c for c in classes if c["name"] == "3A1")
    att_resp = await client.post(
        "/api/v1/attendance/batch",
        headers=t_headers,
        json={
            "class_id": cls_3a1["id"],
            "attendance_date": str(date.today()),
            "session": "morning",
            "entries": [{"student_id": child_id, "status": "absent_unexcused", "meal_registered": True}],
        },
    )
    assert att_resp.status_code == 200
    assert att_resp.json()["absence_alerts_sent"] >= 1

    notifs = (await client.get("/api/v1/notifications/me", headers=p_headers)).json()
    assert any(n["category"] == "attendance" for n in notifs)

    headcount = (await client.get(f"/api/v1/attendance/meal-headcount?target_date={date.today()}", headers=t_headers)).json()
    assert headcount["absent_deductions"] >= 1

    # TT27 batch gradebook update + PDF & Excel export
    subjects = (await client.get("/api/v1/curriculum/subjects", headers=t_headers)).json()
    toan = next(s for s in subjects if s["code"] == "TOAN")
    years = (await client.get("/api/v1/academic-years", headers=t_headers)).json()

    put_resp = await client.put(
        "/api/v1/grades/tt27/batch",
        headers=t_headers,
        json={
            "class_id": cls_3a1["id"],
            "subject_id": toan["id"],
            "academic_year_id": years[0]["id"],
            "term_code": "mid_1",
            "entries": [{"student_id": child_id, "level": "T", "exam_score": 9.5, "teacher_comment": "Hoàn thành tốt"}],
        },
    )
    assert put_resp.status_code == 200

    pdf_resp = await client.get(f"/api/v1/reports/export/pdf?class_id={cls_3a1['id']}", headers=a_headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content[:4] == b"%PDF"

    xlsx_resp = await client.get(f"/api/v1/reports/export/excel?class_id={cls_3a1['id']}", headers=a_headers)
    assert xlsx_resp.status_code == 200
    assert xlsx_resp.content[:2] == b"PK"
