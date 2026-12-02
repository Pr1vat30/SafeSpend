"""API tests of the dashboard (RF_CG_2, RF_SAL_2, RF_CF_6) on PostgreSQL."""

from decimal import Decimal

from tests.simulation.conftest import day

DASHBOARD = "/api/v1/dashboard"


async def add_rule(sql, id_user: int, category: int, name: str, amount: str, first) -> None:
    await sql(
        "INSERT INTO recurring_rule (id_user, id_category, name, type, amount, frequency, "
        "first_occurrence_date) VALUES (:u, :c, :n, 'expense', :a, 'monthly', :d)",
        u=id_user,
        c=category,
        n=name,
        a=Decimal(amount),
        d=first,
    )


async def test_initial_balance_required(api, user):
    response = await api.get(DASHBOARD, headers=user["headers"])

    assert response.status_code == 409


async def test_main_page_data(api, user, sql, finances, monthly_income):
    category = await finances(user["id"], balance="1500", buffer="300", on=day(0))
    await monthly_income(user["id"], category, "1400", day(17))
    for offset in range(1, 8):  # seven expenses: only the next five are shown
        await add_rule(sql, user["id"], category, f"Spesa {offset}", "10", day(offset))

    response = await api.get(DASHBOARD, headers=user["headers"])

    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert (data["reconciled_balance"], data["safety_buffer"]) == ("1500.00", "300.00")
    assert data["reconciliation_reminder"] is False
    assert [e["name"] for e in data["upcoming_expenses"]] == [f"Spesa {n}" for n in range(1, 6)]
    projection = data["projection"]
    assert projection["risk_level"] == "Sostenibile"
    assert Decimal(projection["safe_to_spend"]) > 0
    assert data["pending_incomes"] == 0


async def test_reminder_after_seven_days_without_reconciliation(api, user, finances):
    await finances(user["id"], balance="1500", buffer="300", on=day(-8))

    data = (await api.get(DASHBOARD, headers=user["headers"])).json()["data"]

    assert (data["days_since_reconciliation"], data["reconciliation_reminder"]) == (8, True)


async def test_pending_incomes_are_counted(api, user, sql, finances):
    await finances(user["id"], balance="1500", buffer="300", on=day(0))
    income = await sql(
        "SELECT id_category FROM category WHERE is_default AND type = 'income' LIMIT 1"
    )
    await sql(
        "INSERT INTO planned_transaction (id_user, id_category, name, type, amount, "
        "planned_date, status) VALUES (:u, :c, 'Fattura', 'income', 2000, :d, "
        "'pending_confirmation')",
        u=user["id"],
        c=income[0][0],
        d=day(-1),
    )

    data = (await api.get(DASHBOARD, headers=user["headers"])).json()["data"]

    assert data["pending_incomes"] == 1
