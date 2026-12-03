from datetime import date

import pytest
from sqlalchemy import delete, func, select

from app.db.session import get_session_factory
from app.modules.future_stubs.models import StudentInvoiceFuture
from app.modules.iam.models import Student
from app.modules.school_ops.hr_models import TeachingPeriodLog
from tests.conftest import login_as


@pytest.mark.asyncio
async def test_admissions_public_apply_room_score_and_enroll(client):
    # 1. Public campaign discovery & online application without authentication
    pub_camps = await client.get("/api/v1/admissions/campaigns/public")
    assert pub_camps.status_code == 200, pub_camps.text
    camp_items = pub_camps.json()["items"]
    assert len(camp_items) >= 1
    camp_id = camp_items[0]["id"]

    app_resp = await client.post(
        "/api/v1/admissions/applications",
        json={
            "campaign_id": camp_id,
            "applicant_name": "Phạm Minh Châu",
            "dob": "2020-05-12",
            "gender": "female",
            "parent_name": "Phạm Quốc Bảo",
            "parent_phone": "0909123456",
            "parent_email": "bao.pham@example.com",
            "application_type": "grade_1",
        },
    )
    assert app_resp.status_code == 201, app_resp.text
    app_data = app_resp.json()
    app_id = app_data["id"]
    assert app_data["status"] == "submitted"

    # 2. Admin assigns exam rooms, scores applicant as passed, and enrolls into class 1A1
    admin_token = await login_as(client, "admin@truongtieuhoc.edu.vn", "School@2026")
    a_headers = {"Authorization": f"Bearer {admin_token}"}

    assign_resp = await client.post(
        f"/api/v1/admissions/campaigns/{camp_id}/assign-rooms",
        headers=a_headers,
        json={"room_prefix": "P.1", "seats_per_room": 20},
    )
    assert assign_resp.status_code == 200, assign_resp.text
    assigned = {item["id"]: item for item in assign_resp.json()["items"]}
    assert app_id in assigned
    assert assigned[app_id]["exam_room"] is not None
    assert assigned[app_id]["exam_seat"] >= 1
    assert assigned[app_id]["status"] == "exam_scheduled"

    score_resp = await client.patch(
        f"/api/v1/admissions/applications/{app_id}/score",
        headers=a_headers,
        json={"exam_score": 9.2, "passing_score": 5.0},
    )
    assert score_resp.status_code == 200, score_resp.text
    assert score_resp.json()["status"] == "passed"

    classes = (await client.get("/api/v1/classes", headers=a_headers)).json()
    cls_1a1 = next(c for c in classes if c["name"] == "1A1")

    enroll_resp = await client.post(
        f"/api/v1/admissions/applications/{app_id}/enroll",
        headers=a_headers,
        json={"class_id": cls_1a1["id"]},
    )
    assert enroll_resp.status_code == 200, enroll_resp.text
    enroll_data = enroll_resp.json()
    assert enroll_data["status"] == "enrolled"
    assert enroll_data["qr_raw_token"].startswith("STUQR_")

    # 3. Newly created student can log in immediately using the issued QR token
    qr_login = await client.post(
        "/api/v1/auth/qr-student-login",
        json={"qr_token": enroll_data["qr_raw_token"]},
    )
    assert qr_login.status_code == 200, qr_login.text
    assert qr_login.json()["user"]["username"] == enroll_data["username"]
    assert "student" in qr_login.json()["user"]["roles"]

    # 4. Audit log captured admissions.enroll
    audit_rows = (
        await client.get("/api/v1/admin/audit-logs?limit=50", headers=a_headers)
    ).json()
    assert any(
        r["action"] == "admissions.enroll" and r["entity_id"] == enroll_data["student_id"]
        for r in audit_rows
    )


@pytest.mark.asyncio
async def test_hr_timesheets_sync_substitution_summary_and_excel(client):
    teacher_token = await login_as(client, "gvcn3a1@truongtieuhoc.edu.vn", "School@2026")
    admin_token = await login_as(client, "admin@truongtieuhoc.edu.vn", "School@2026")
    t_headers = {"Authorization": f"Bearer {teacher_token}"}
    a_headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. Check-in and check-out
    ci = await client.post(
        "/api/v1/timesheets/check-in",
        headers=t_headers,
        json={"status": "present", "note": "Check-in sáng"},
    )
    assert ci.status_code == 200, ci.text
    assert ci.json()["check_in_at"] is not None

    co = await client.post(
        "/api/v1/timesheets/check-out",
        headers=t_headers,
        json={"note": "Check-out chiều"},
    )
    assert co.status_code == 200, co.text
    assert co.json()["check_out_at"] is not None

    # 2. Idempotent sync from Timetable (Mod 11)
    async with get_session_factory()() as db:
        await db.execute(
            delete(TeachingPeriodLog).where(
                TeachingPeriodLog.taught_date >= date(2026, 10, 1),
                TeachingPeriodLog.taught_date <= date(2026, 10, 31),
            )
        )
        await db.commit()

    sync1 = await client.post(
        "/api/v1/timesheets/sync-from-timetable",
        headers=a_headers,
        json={"start_date": "2026-10-05", "end_date": "2026-10-10"},
    )
    assert sync1.status_code == 200, sync1.text
    assert sync1.json()["created_count"] >= 1

    sync2 = await client.post(
        "/api/v1/timesheets/sync-from-timetable",
        headers=a_headers,
        json={"start_date": "2026-10-05", "end_date": "2026-10-10"},
    )
    assert sync2.status_code == 200
    assert sync2.json()["created_count"] == 0

    # 3. Log extra substitution periods for GVCN 3A1
    classes = (await client.get("/api/v1/classes", headers=a_headers)).json()
    cls_3a1 = next(c for c in classes if c["name"] == "3A1")
    subjects = (await client.get("/api/v1/curriculum/subjects", headers=a_headers)).json()
    subj_toan = subjects[0]

    sub_resp = await client.post(
        "/api/v1/timesheets/teaching-logs",
        headers=t_headers,
        json={
            "class_id": cls_3a1["id"],
            "subject_id": subj_toan["id"],
            "taught_date": "2026-10-08",
            "periods_count": 2,
            "status": "substituted",
            "note": "Dạy thay GVBM nghỉ phép",
        },
    )
    assert sub_resp.status_code == 201, sub_resp.text

    summary = (
        await client.get("/api/v1/timesheets/teaching-summary?month=2026-10", headers=a_headers)
    ).json()
    gv1_row = next(r for r in summary["items"] if r["staff_code"] == "GV001")
    assert gv1_row["substituted_periods"] >= 2
    assert gv1_row["total_payable_periods"] == (
        gv1_row["taught_periods"] + gv1_row["substituted_periods"]
    )

    # 4. Export Excel (.xlsx PK header)
    xlsx = await client.get("/api/v1/timesheets/export-excel?month=2026-10", headers=a_headers)
    assert xlsx.status_code == 200
    assert xlsx.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert xlsx.content[:2] == b"PK"


@pytest.mark.asyncio
async def test_orders_inventory_append_only_low_stock_and_cancel_compensation(client):
    parent_token = await login_as(client, "phuhuynh1@truongtieuhoc.edu.vn", "Phuhuynh@2026")
    warehouse_token = await login_as(client, "bepkho@truongtieuhoc.edu.vn", "School@2026")
    p_headers = {"Authorization": f"Bearer {parent_token}"}
    w_headers = {"Authorization": f"Bearer {warehouse_token}"}

    me_p = (await client.get("/api/v1/auth/me", headers=p_headers)).json()
    child_id = me_p["children"][0]["id"]

    catalog = (await client.get("/api/v1/orders/catalog", headers=p_headers)).json()["items"]
    sgk = next(it for it in catalog if it["sku"] == "SGK_KNTT_3")
    initial_stock = sgk["current_stock"]
    assert initial_stock >= 15

    # 1. Parent places order (no Mod 17 invoice created)
    ord_resp = await client.post(
        "/api/v1/orders",
        headers=p_headers,
        json={
            "student_id": child_id,
            "order_type": "books",
            "notes": "Mua bộ sách giáo khoa Lớp 3",
            "items": [
                {
                    "inventory_item_id": sgk["id"],
                    "quantity": 11,
                    "size_or_variant": "Bộ đủ 10 quyển",
                }
            ],
        },
    )
    assert ord_resp.status_code == 201, ord_resp.text
    order_data = ord_resp.json()
    order_id = order_data["id"]
    assert order_data["status"] == "pending"

    # 2. Approving order deducts stock via immutable 'out' StockMovement and triggers low-stock alert
    app_ord = await client.post(f"/api/v1/orders/{order_id}/approve", headers=w_headers)
    assert app_ord.status_code == 200, app_ord.text
    assert app_ord.json()["status"] == "approved"

    balances = (await client.get("/api/v1/inventory/balances", headers=w_headers)).json()["items"]
    sgk_bal = next(b for b in balances if b["sku"] == "SGK_KNTT_3")
    assert sgk_bal["current_stock"] == initial_stock - 11
    assert sgk_bal["is_low_stock"] is True

    alerts = (await client.get("/api/v1/inventory/low-stock-alerts", headers=w_headers)).json()["items"]
    assert any(a["sku"] == "SGK_KNTT_3" for a in alerts)

    # Confirm zero StudentInvoiceFuture rows were created (no Mod 17 debt)
    async with get_session_factory()() as db:
        inv_count = (await db.execute(select(func.count(StudentInvoiceFuture.id)))).scalar_one()
        assert inv_count == 0

    # 3. Cancelling an approved order appends a compensating 'in' StockMovement (append-only ledger)
    cancel_resp = await client.post(f"/api/v1/orders/{order_id}/cancel", headers=w_headers)
    assert cancel_resp.status_code == 200, cancel_resp.text
    assert cancel_resp.json()["status"] == "cancelled"

    balances_after = (await client.get("/api/v1/inventory/balances", headers=w_headers)).json()["items"]
    sgk_bal_after = next(b for b in balances_after if b["sku"] == "SGK_KNTT_3")
    assert sgk_bal_after["current_stock"] == initial_stock

    movements = (
        await client.get(f"/api/v1/inventory/movements?item_id={sgk['id']}", headers=w_headers)
    ).json()["items"]
    assert any(m["ref_order_id"] == order_id and m["movement_type"] == "out" for m in movements)
    assert any(m["ref_order_id"] == order_id and m["movement_type"] == "in" for m in movements)

    # 4. Append-only enforcement: no PUT/DELETE routes exist on stock movements
    assert (await client.put("/api/v1/inventory/movements", headers=w_headers)).status_code == 405
    assert (await client.delete("/api/v1/inventory/movements", headers=w_headers)).status_code == 405


@pytest.mark.asyncio
async def test_future_backlog_flags_and_stubs(client):
    status_resp = await client.get("/api/v1/future/status")
    assert status_resp.status_code == 200
    data = status_resp.json()
    assert data["enable_bus_module"] is False
    assert data["enable_finance_module"] is False
    assert data["enable_zalo_oa"] is False

    assert (await client.get("/api/v1/bus/routes")).status_code == 501
    assert (await client.get("/api/v1/finance/invoices")).status_code == 501
    assert (await client.post("/api/v1/zalo/test")).status_code == 501
