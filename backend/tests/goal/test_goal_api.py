"""API tests of the savings goals (RF_OBI_1, RF_OBI_2) on PostgreSQL."""

from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.controller.goal.goal_controller import get_goal_service
from tests.simulation.conftest import day

GOALS = "/api/v1/goals"


def goal_body(**overrides) -> dict:
    body = {
        "name": "Fondo emergenze",
        "target_amount": "1000.00",
        "installment_frequency": "monthly",
        "installment_amount": "100.00",
        "deadline": day(300).isoformat(),
    }
    body.update(overrides)
    return body


async def accrual_rule(sql, goal_id: int):
    rows = await sql(
        "SELECT type, amount, frequency, end_date, status, is_installment FROM recurring_rule "
        "WHERE id_goal = :g",
        g=goal_id,
    )
    return rows[0] if rows else None


async def run_daily_check(engine, today) -> int:
    sessions = async_sessionmaker(bind=engine, expire_on_commit=False, class_=AsyncSession)
    async with sessions() as session:
        changed = await get_goal_service(session).check_goal_status(today)
        await session.commit()
    return changed


async def test_create_goal_creates_the_linked_saving_rule(api, user, sql):
    response = await api.post(GOALS, json=goal_body(), headers=user["headers"])

    assert response.status_code == 201, response.text
    goal = response.json()["data"]
    assert (goal["status"], goal["saved_amount"], goal["progress_percentage"]) == (
        "active",
        "0.00",
        0.0,
    )
    rule = await accrual_rule(sql, goal["id_goal"])
    assert rule.type == "saving" and rule.frequency == "monthly"
    assert str(rule.amount) == "100.00" and rule.end_date == day(300)
    assert rule.is_installment is False
    assert goal["id_recurring_rule"] is not None

    listed = await api.get(GOALS, headers=user["headers"])
    assert [g["name"] for g in listed.json()["data"]["goals"]] == ["Fondo emergenze"]


async def test_risky_accrual_needs_confirmation(api, user, finances, sql):
    # 500 € reconciled, Safety Buffer 300 €: an accrual of 250 € today leaves 250 € (Attenzione)
    await finances(user["id"], balance="500", buffer="300", on=day(0))
    body = goal_body(installment_amount="250.00", deadline=day(20).isoformat())

    refused = await api.post(GOALS, json=body, headers=user["headers"])
    assert refused.status_code == 409
    assert "Attenzione" in refused.json()["error"]
    assert await sql("SELECT 1 FROM goal WHERE id_user = :u", u=user["id"]) == []

    confirmed = await api.post(GOALS, json={**body, "confirm_risk": True}, headers=user["headers"])
    assert confirmed.status_code == 201


async def test_sustainable_accrual_is_saved_without_confirmation(api, user, finances):
    await finances(user["id"], balance="2000", buffer="300", on=day(0))

    response = await api.post(GOALS, json=goal_body(), headers=user["headers"])

    assert response.status_code == 201


async def test_update_changes_the_rule_too(api, user, sql):
    goal = (await api.post(GOALS, json=goal_body(), headers=user["headers"])).json()["data"]

    response = await api.patch(
        f"{GOALS}/{goal['id_goal']}",
        json={"installment_amount": "150.00", "name": "Viaggio"},
        headers=user["headers"],
    )

    assert response.status_code == 200, response.text
    assert response.json()["data"]["installment_amount"] == "150.00"
    rule = await accrual_rule(sql, goal["id_goal"])
    assert str(rule.amount) == "150.00"
    rows = await sql("SELECT name FROM recurring_rule WHERE id_goal = :g", g=goal["id_goal"])
    assert rows[0].name == "Accantonamento: Viaggio"


async def test_installment_above_target_is_rejected(api, user):
    goal = (await api.post(GOALS, json=goal_body(), headers=user["headers"])).json()["data"]

    response = await api.patch(
        f"{GOALS}/{goal['id_goal']}", json={"installment_amount": "2000"}, headers=user["headers"]
    )

    assert response.status_code == 422


async def test_suspending_a_goal_suspends_its_accruals(api, user, sql):
    goal = (await api.post(GOALS, json=goal_body(), headers=user["headers"])).json()["data"]

    await api.patch(
        f"{GOALS}/{goal['id_goal']}", json={"status": "suspended"}, headers=user["headers"]
    )

    assert (await accrual_rule(sql, goal["id_goal"])).status == "suspended"


async def test_delete_removes_goal_and_rule(api, user, sql):
    goal = (await api.post(GOALS, json=goal_body(), headers=user["headers"])).json()["data"]

    response = await api.delete(f"{GOALS}/{goal['id_goal']}", headers=user["headers"])

    assert response.status_code == 200
    assert await accrual_rule(sql, goal["id_goal"]) is None
    assert await sql("SELECT 1 FROM goal WHERE id_goal = :g", g=goal["id_goal"]) == []


async def test_goals_of_other_users_are_not_found(api, user):
    response = await api.get(f"{GOALS}/999999999", headers=user["headers"])

    assert response.status_code == 404


async def test_daily_check_expires_goal_and_extension_restarts_it(api, user, sql, engine):
    goal = (await api.post(GOALS, json=goal_body(), headers=user["headers"])).json()["data"]
    await sql("UPDATE goal SET deadline = :d WHERE id_goal = :g", d=day(-1), g=goal["id_goal"])

    assert await run_daily_check(engine, day(0)) >= 1
    expired = (await api.get(f"{GOALS}/{goal['id_goal']}", headers=user["headers"])).json()
    assert expired["data"]["status"] == "expired"
    assert (await accrual_rule(sql, goal["id_goal"])).status == "suspended"

    response = await api.post(
        f"{GOALS}/{goal['id_goal']}/extend",
        json={"new_deadline": day(60).isoformat()},
        headers=user["headers"],
    )

    assert response.status_code == 200, response.text
    assert response.json()["data"]["status"] == "active"
    rule = await accrual_rule(sql, goal["id_goal"])
    assert (rule.status, rule.end_date) == ("active", day(60))


async def test_daily_check_completes_a_reached_goal(api, user, sql, engine):
    goal = (await api.post(GOALS, json=goal_body(), headers=user["headers"])).json()["data"]
    await sql(
        'INSERT INTO "transaction" (id_user, id_category, id_recurring_rule, type, amount, '
        "transaction_date, occurrence_date, origin) "
        "SELECT id_user, id_category, id_recurring_rule, 'expense', 1000, :d, :d, 'recurring' "
        "FROM recurring_rule WHERE id_goal = :g",
        d=day(0) - timedelta(days=1),
        g=goal["id_goal"],
    )

    await run_daily_check(engine, day(0))

    read = (await api.get(f"{GOALS}/{goal['id_goal']}", headers=user["headers"])).json()["data"]
    assert (read["status"], read["progress_percentage"]) == ("completed", 100.0)
    assert (await accrual_rule(sql, goal["id_goal"])).status == "terminated"
