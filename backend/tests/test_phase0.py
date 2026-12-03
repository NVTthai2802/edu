import base64
import io

from docx import Document
import openpyxl
from PIL import Image, ImageDraw
import pytest

from tests.conftest import login_as


def _make_circle_png_b64() -> str:
    img = Image.new("RGB", (256, 256), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.ellipse((48, 48, 208, 208), outline=(0, 0, 0), width=14)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


@pytest.mark.asyncio
async def test_health_and_onnx_models_status(client):
    resp = await client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"

    m_resp = await client.get("/api/v1/ai/models/status")
    assert m_resp.status_code == 200
    models = {m["model_key"]: m for m in m_resp.json()["models"]}
    assert models["number"]["available"] is True
    assert models["number"]["loaded"] is True
    assert models["shape"]["available"] is True
    assert models["shape"]["loaded"] is True


@pytest.mark.asyncio
async def test_auth_rbac_kid_pin_and_student_qr(client):
    admin_token = await login_as(client, "admin@truongtieuhoc.edu.vn", "School@2026")
    parent_token = await login_as(client, "phuhuynh1@truongtieuhoc.edu.vn", "Phuhuynh@2026")
    teacher_token = await login_as(client, "gvcn3a1@truongtieuhoc.edu.vn", "School@2026")

    # RBAC check: teacher cannot access admin roles/audit logs
    forbidden = await client.get(
        "/api/v1/admin/roles", headers={"Authorization": f"Bearer {teacher_token}"}
    )
    assert forbidden.status_code == 403

    # Admin can inspect roles & audit logs
    roles_resp = await client.get(
        "/api/v1/admin/roles", headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert roles_resp.status_code == 200
    assert len(roles_resp.json()) == 10

    # Parent enters Kid Mode for linked child HS001
    me_resp = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {parent_token}"})
    assert me_resp.status_code == 200
    children = me_resp.json()["children"]
    assert len(children) >= 1
    child_id = children[0]["id"]

    kid_resp = await client.post(
        "/api/v1/auth/kid-mode/enter",
        headers={"Authorization": f"Bearer {parent_token}"},
        json={"student_id": child_id},
    )
    assert kid_resp.status_code == 200
    kid_token = kid_resp.json()["access_token"]
    assert kid_resp.json()["user"]["kid_mode"] is True

    # Kid Mode cannot edit consent or access admin
    consent_deny = await client.put(
        f"/api/v1/parents/consents/{child_id}",
        headers={"Authorization": f"Bearer {kid_token}"},
        json={"allow_camera_snapshot_storage": True, "retention_days": 30},
    )
    assert consent_deny.status_code == 403

    # Wrong PIN fails
    wrong_pin = await client.post(
        "/api/v1/auth/verify-pin",
        headers={"Authorization": f"Bearer {kid_token}"},
        json={"pin": "9999"},
    )
    assert wrong_pin.status_code == 403

    # Correct PIN 1234 returns parent token
    ok_pin = await client.post(
        "/api/v1/auth/verify-pin",
        headers={"Authorization": f"Bearer {kid_token}"},
        json={"pin": "1234"},
    )
    assert ok_pin.status_code == 200
    assert ok_pin.json()["verified"] is True
    assert "parent" in ok_pin.json()["user"]["roles"]

    # Student QR login works with seeded demo QR token
    qr_login = await client.post(
        "/api/v1/auth/qr-student-login",
        json={"qr_token": "DEMO_QR_MINHAN_3A1"},
    )
    assert qr_login.status_code == 200
    assert "student" in qr_login.json()["user"]["roles"]


@pytest.mark.asyncio
async def test_mod1_5_excel_import_qr_rotate_and_parent_invite(client):
    admin_token = await login_as(client, "admin@truongtieuhoc.edu.vn", "School@2026")
    headers = {"Authorization": f"Bearer {admin_token}"}

    # Build Excel file in-memory
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["student_code", "full_name", "gender", "class_name", "boarding_enrolled"])
    ws.append(["HS901", "Đặng Ngọc Linh", "Nữ", "3A1", "true"])
    ws.append(["HS902", "Bùi Quang Huy", "Nam", "2A1", "false"])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    imp_resp = await client.post(
        "/api/v1/students/import-excel",
        headers=headers,
        files={"file": ("students.xlsx", buf.read(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert imp_resp.status_code == 200, imp_resp.text
    assert imp_resp.json()["created"] + imp_resp.json()["updated"] >= 2

    # Find HS901, rotate QR, and verify QR login works
    list_resp = await client.get("/api/v1/students?search=HS901", headers=headers)
    assert list_resp.status_code == 200
    hs901 = list_resp.json()[0]
    assert "3A1" in hs901["class_names"]

    rot_resp = await client.post(f"/api/v1/students/{hs901['id']}/rotate-qr", headers=headers)
    assert rot_resp.status_code == 200
    new_qr = rot_resp.json()["qr_token"]
    assert rot_resp.json()["qr_image_data_url"].startswith("data:image/png;base64,")

    qr_login = await client.post("/api/v1/auth/qr-student-login", json={"qr_token": new_qr})
    assert qr_login.status_code == 200
    assert qr_login.json()["user"]["full_name"] == "Đặng Ngọc Linh"

    # Generate parent invite and claim by phuhuynh1
    inv_resp = await client.post(f"/api/v1/students/{hs901['id']}/parent-invite", headers=headers)
    assert inv_resp.status_code == 200
    invite_code = inv_resp.json()["invite_code"]

    parent_token = await login_as(client, "phuhuynh1@truongtieuhoc.edu.vn", "Phuhuynh@2026")
    claim_resp = await client.post(
        "/api/v1/parents/claim-invite",
        headers={"Authorization": f"Bearer {parent_token}"},
        json={"invite_code": invite_code},
    )
    assert claim_resp.status_code == 200
    assert claim_resp.json()["status"] == "linked"

    # Audit logs recorded
    audit_resp = await client.get("/api/v1/admin/audit-logs?limit=20", headers=headers)
    assert audit_resp.status_code == 200
    actions = [a["action"] for a in audit_resp.json()]
    assert "student.rotate_qr" in actions


@pytest.mark.asyncio
async def test_migrated_ai_onnx_speech_and_documents(client):
    token = await login_as(client, "gvcn3a1@truongtieuhoc.edu.vn", "School@2026")
    headers = {"Authorization": f"Bearer {token}"}

    img_b64 = _make_circle_png_b64()

    # ONNX shape (quickdraw.onnx) & number (best.onnx) inference
    shape_resp = await client.post(
        "/api/v1/ai/vision/recognize",
        headers=headers,
        json={"model_key": "shape", "image": img_b64},
    )
    assert shape_resp.status_code == 200, shape_resp.text
    assert shape_resp.json()["model_key"] == "shape"
    assert "latency_ms" in shape_resp.json()

    num_resp = await client.post(
        "/api/v1/ai/vision/recognize",
        headers=headers,
        json={"model_key": "number", "image": img_b64},
    )
    assert num_resp.status_code == 200, num_resp.text
    assert num_resp.json()["model_key"] == "number"

    # Vietnamese reading evaluation
    stt_resp = await client.post(
        "/api/v1/ai/speech/evaluate-reading",
        headers=headers,
        json={
            "reference_text": "Buổi sáng em đi học cùng các bạn",
            "spoken_text": "Buổi sáng em đi học với bạn",
        },
    )
    assert stt_resp.status_code == 200
    stt_data = stt_resp.json()
    assert stt_data["total_words"] == 8
    assert stt_data["accuracy"] > 50
    assert len(stt_data["wrong_words"]) >= 1

    # DOCX extraction & summarization
    doc = Document()
    doc.add_paragraph("Hôm nay chúng ta học bài bảng nhân 6. Các em cần thuộc lòng kết quả phép nhân và vận dụng giải toán có lời văn.")
    doc.add_paragraph("Hoạt động khởi động giúp học sinh ôn tập kiến thức cũ thật vui vẻ.")
    doc_buf = io.BytesIO()
    doc.save(doc_buf)
    doc_buf.seek(0)

    ext_resp = await client.post(
        "/api/v1/ai/documents/extract",
        headers=headers,
        files={"file": ("bai_giang.docx", doc_buf.read(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert ext_resp.status_code == 200, ext_resp.text
    assert ext_resp.json()["needs_vision_ocr"] is False
    assert "bảng nhân 6" in ext_resp.json()["text"]

    # Image upload triggers needs_vision_ocr=True
    img_raw = base64.b64decode(img_b64.split(",", 1)[1])
    img_ext_resp = await client.post(
        "/api/v1/ai/documents/extract",
        headers=headers,
        files={"file": ("trang_sgk.png", img_raw, "image/png")},
    )
    assert img_ext_resp.status_code == 200
    assert img_ext_resp.json()["needs_vision_ocr"] is True
