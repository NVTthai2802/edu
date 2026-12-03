from datetime import date
import json

from fastapi.testclient import TestClient
import pytest

from app.main import app
from tests.conftest import login_as


@pytest.mark.asyncio
async def test_menu_allergy_alert_and_medical_visit_notification(client):
    kitchen_token = await login_as(client, "bepkho@truongtieuhoc.edu.vn", "School@2026")
    med_token = await login_as(client, "yte@truongtieuhoc.edu.vn", "School@2026")
    parent_token = await login_as(client, "phuhuynh1@truongtieuhoc.edu.vn", "Phuhuynh@2026")

    # Menu allergy alert cross-matches today's menu (đậu phộng) with HS001 health profile (đậu phộng)
    alert_resp = await client.get(
        f"/api/v1/menus/{date.today()}/allergy-alerts",
        headers={"Authorization": f"Bearer {kitchen_token}"},
    )
    assert alert_resp.status_code == 200, alert_resp.text
    alert_data = alert_resp.json()
    assert alert_data["menu_found"] is True
    assert alert_data["alerts_count"] >= 1
    assert any(a["student_code"] == "HS001" for a in alert_data["alerts"])

    # Medical visit automatically sends notification to linked parent
    me_p = (await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {parent_token}"})).json()
    child_id = me_p["children"][0]["id"]

    visit_resp = await client.post(
        "/api/v1/medical/visits",
        headers={"Authorization": f"Bearer {med_token}"},
        json={
            "student_id": child_id,
            "symptoms": "Đau bụng nhẹ sau giờ ra chơi",
            "temperature_c": 37.2,
            "action_taken": "Nghỉ ngơi tại phòng y tế, uống nước ấm",
        },
    )
    assert visit_resp.status_code == 201
    assert visit_resp.json()["parent_notified"] is True

    notifs = (
        await client.get("/api/v1/notifications/me", headers={"Authorization": f"Bearer {parent_token}"})
    ).json()
    assert any(n["category"] == "medical" for n in notifs)


@pytest.mark.asyncio
async def test_news_moderation_survey_analytics_events_and_clubs(client):
    parent_token = await login_as(client, "phuhuynh1@truongtieuhoc.edu.vn", "Phuhuynh@2026")
    admin_token = await login_as(client, "admin@truongtieuhoc.edu.vn", "School@2026")
    p_headers = {"Authorization": f"Bearer {parent_token}"}
    a_headers = {"Authorization": f"Bearer {admin_token}"}

    # News comment by parent starts pending -> admin moderates to approved
    news = (await client.get("/api/v1/news", headers=p_headers)).json()
    post_id = news[0]["id"]
    c_resp = await client.post(
        f"/api/v1/news/{post_id}/comments",
        headers=p_headers,
        json={"content": "Cảm ơn nhà trường đã cập nhật thông tin rất kịp thời!"},
    )
    assert c_resp.status_code == 201
    assert c_resp.json()["moderation_status"] == "pending"

    mod_resp = await client.patch(
        f"/api/v1/news/comments/{c_resp.json()['id']}/moderate?decision=approved",
        headers=a_headers,
    )
    assert mod_resp.status_code == 200
    assert mod_resp.json()["moderation_status"] == "approved"

    # Survey response + analytics aggregation
    surveys = (await client.get("/api/v1/surveys", headers=p_headers)).json()
    s_id = surveys[0]["id"]
    sub_resp = await client.post(
        f"/api/v1/surveys/{s_id}/responses",
        headers=p_headers,
        json={"answers": {"q1": "Rất hài lòng", "q2": "Cơm thịt/cá"}},
    )
    assert sub_resp.status_code == 201

    analytics = (await client.get(f"/api/v1/surveys/{s_id}/analytics", headers=a_headers)).json()
    assert analytics["total_responses"] >= 1
    assert analytics["questions"][0]["options"][0]["option"] == "Rất hài lòng"

    # Event consent & Club enrollment
    me_p = (await client.get("/api/v1/auth/me", headers=p_headers)).json()
    child_id = me_p["children"][0]["id"]
    events = (await client.get("/api/v1/events", headers=p_headers)).json()
    ev_resp = await client.post(
        f"/api/v1/events/{events[0]['id']}/consent",
        headers=p_headers,
        json={"student_id": child_id, "consent_status": "approved"},
    )
    assert ev_resp.status_code == 200
    assert ev_resp.json()["consent_status"] == "approved"

    clubs = (await client.get("/api/v1/clubs", headers=p_headers)).json()
    club_resp = await client.post(
        f"/api/v1/clubs/{clubs[0]['id']}/enroll",
        headers=p_headers,
        json={"student_id": child_id},
    )
    assert club_resp.status_code == 200
    assert club_resp.json()["status"] == "enrolled"


def test_realtime_websocket_chat_delivery():
    # Sync TestClient verifies full WebSocket handshake + live message push over /ws/v1/realtime
    with TestClient(app) as tc:
        p_login = tc.post(
            "/api/v1/auth/login",
            json={"identifier": "phuhuynh1@truongtieuhoc.edu.vn", "password": "Phuhuynh@2026"},
        )
        t_login = tc.post(
            "/api/v1/auth/login",
            json={"identifier": "gvcn3a1@truongtieuhoc.edu.vn", "password": "School@2026"},
        )
        p_token = p_login.json()["access_token"]
        t_token = t_login.json()["access_token"]

        convs = tc.get("/api/v1/conversations", headers={"Authorization": f"Bearer {p_token}"}).json()
        conv_id = convs[0]["id"]

        with tc.websocket_connect(f"/ws/v1/realtime?token={p_token}") as ws:
            hello = json.loads(ws.receive_text())
            assert hello["type"] == "connected"

            send_resp = tc.post(
                f"/api/v1/conversations/{conv_id}/messages",
                headers={"Authorization": f"Bearer {t_token}"},
                json={"body": "Nhắn tin realtime tới phụ huynh từ GVCN 3A1!"},
            )
            assert send_resp.status_code == 201

            pushed = json.loads(ws.receive_text())
            assert pushed["type"] == "chat_message"
            assert pushed["conversation_id"] == conv_id
            assert "GVCN 3A1" in pushed["message"]["body"]
