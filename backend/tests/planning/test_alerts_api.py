"""Alerts endpoints (RF_CG_3): the dashboard list and marking an alert as read."""

from sqlalchemy import text

from tests.transaction.helpers import headers

URL = "/api/v1/alerts"


async def add_alert(db_session, user, alert_type, status="active") -> int:
    resolved_at = "now()" if status == "resolved" else "NULL"
    result = await db_session.execute(
        text(
            "INSERT INTO alert (id_user, type, message, status, resolved_at)"
            f" VALUES (:u, :t, 'Messaggio di prova', :s, {resolved_at}) RETURNING id_alert"
        ),
        {"u": user, "t": alert_type, "s": status},
    )
    return result.scalar_one()


async def test_requires_a_user(db_client):
    response = await db_client.get(URL)
    assert response.status_code == 401
    assert response.json()["success"] is False


async def test_dashboard_shows_only_own_open_alerts(db_client, db_session, user_id, other_user_id):
    await add_alert(db_session, user_id, "risk_level", "active")
    await add_alert(db_session, user_id, "sts_drop", "read")
    await add_alert(db_session, user_id, "impending_expense", "resolved")
    await add_alert(db_session, other_user_id, "risk_level", "active")

    response = await db_client.get(URL, headers=headers(user_id))
    assert response.status_code == 200
    alerts = response.json()["data"]
    assert sorted(a["type"] for a in alerts) == ["risk_level", "sts_drop"]
    assert all(a["status"] in ("active", "read") for a in alerts)


async def test_dashboard_is_empty_without_alerts(db_client, user_id):
    response = await db_client.get(URL, headers=headers(user_id))
    assert response.json()["data"] == []


async def test_mark_read(db_client, db_session, user_id):
    alert_id = await add_alert(db_session, user_id, "risk_level", "active")
    response = await db_client.post(f"{URL}/{alert_id}/read", headers=headers(user_id))
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "read"

    again = await db_client.post(f"{URL}/{alert_id}/read", headers=headers(user_id))
    assert again.status_code == 200
    assert again.json()["data"]["status"] == "read"


async def test_mark_read_of_another_user_or_missing_is_not_found(
    db_client, db_session, user_id, other_user_id
):
    alert_id = await add_alert(db_session, other_user_id, "risk_level", "active")
    other = await db_client.post(f"{URL}/{alert_id}/read", headers=headers(user_id))
    assert other.status_code == 404
    missing = await db_client.post(f"{URL}/999999999/read", headers=headers(user_id))
    assert missing.status_code == 404


async def test_mark_read_of_a_resolved_alert_gives_conflict(db_client, db_session, user_id):
    alert_id = await add_alert(db_session, user_id, "sts_drop", "resolved")
    response = await db_client.post(f"{URL}/{alert_id}/read", headers=headers(user_id))
    assert response.status_code == 409
