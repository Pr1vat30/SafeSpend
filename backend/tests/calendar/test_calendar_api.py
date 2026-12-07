"""API tests of the monthly calendar (RF_CG_1, GET /api/v1/calendar) on PostgreSQL.

The data are those of SC_RF_PRE_3/SC_RF_PRE_5 for Gilberto: balance 1500 € reconciled today,
Safety Buffer 300 €, salary of 1400 € in 17 days, rent of 650 € in 5 days.
"""

from datetime import date
from decimal import Decimal

import pytest

from tests.profile.conftest import PASSWORD, registration
from tests.simulation.conftest import day

CALENDAR = "/api/v1/calendar"


async def gilberto(sql, finances, monthly_income, id_user: int) -> int:
    category = await finances(id_user, balance="1500", buffer="300", on=day(0))
    await monthly_income(id_user, category, "1400", day(17))
    await rule(sql, id_user, category, "Affitto", "expense", "650", day(5))
    return category


async def rule(sql, id_user, category, name, kind, amount, first, **extra) -> int:
    columns = ", ".join(
        [
            "id_user",
            "id_category",
            "name",
            "type",
            "amount",
            "frequency",
            "first_occurrence_date",
            *extra,
        ]
    )
    values = ", ".join([":u", ":c", ":n", ":t", ":a", "'monthly'", ":d", *(f":{k}" for k in extra)])
    rows = await sql(
        f"INSERT INTO recurring_rule ({columns}) VALUES ({values}) RETURNING id_recurring_rule",
        u=id_user,
        c=category,
        n=name,
        t=kind,
        a=Decimal(amount),
        d=first,
        **extra,
    )
    return rows[0][0]


async def planned(sql, id_user, category, name, amount, on, status="planned") -> None:
    await sql(
        "INSERT INTO planned_transaction (id_user, id_category, name, type, amount, "
        "planned_date, status) VALUES (:u, :c, :n, 'expense', :a, :d, :s)",
        u=id_user,
        c=category,
        n=name,
        a=Decimal(amount),
        d=on,
        s=status,
    )


def month_of(value: date) -> str:
    return value.strftime("%Y-%m")


async def horizon(api, headers) -> dict:
    """The calendar days of the whole horizon (today + 29 days), across the months it spans."""
    days, balances, months = {}, {}, []
    for month in sorted({month_of(day(0)), month_of(day(29))}):
        response = await api.get(CALENDAR, params={"month": month}, headers=headers)
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        months.append(data)
        days.update({d["date"]: d for d in data["days"]})
        balances.update(
            {date.fromisoformat(b["date"]): Decimal(b["balance"]) for b in data["daily_balances"]}
        )
    return {"days": days, "balances": balances, "months": months}


def names(calendar: dict, on: date) -> list[str]:
    return [e["name"] for e in calendar["days"].get(on.isoformat(), {"entries": []})["entries"]]


async def test_scenario_month_of_gilberto(api, user, sql, finances, monthly_income):
    category = await gilberto(sql, finances, monthly_income, user["id"])
    await planned(sql, user["id"], category, "Bollo auto", "120", day(10))

    calendar = await horizon(api, user["headers"])

    rent = calendar["days"][day(5).isoformat()]
    assert [
        (e["name"], e["type"], e["amount"], e["source"], e["frequency"]) for e in rent["entries"]
    ] == [("Affitto", "expense", "650.00", "recurring", "monthly")]
    assert rent["entries"][0]["category_name"] == "Abbigliamento"
    assert (rent["total_income"], rent["total_expense"]) == ("0.00", "650.00")
    assert names(calendar, day(10)) == ["Bollo auto"]
    assert calendar["days"][day(10).isoformat()]["entries"][0]["source"] == "planned"
    assert names(calendar, day(17)) == ["Stipendio"]
    # Only days with movements are listed; every day of the horizon has its balance.
    assert set(calendar["days"]) == {day(n).isoformat() for n in (5, 10, 17)}
    assert len(calendar["balances"]) == 30
    month = calendar["months"][0]
    assert (month["horizon_start"], month["horizon_end"]) == (
        day(0).isoformat(),
        day(29).isoformat(),
    )
    assert month["forecast_unavailable_reason"] is None


async def test_end_of_day_balance_follows_the_movements(api, user, sql, finances, monthly_income):
    await gilberto(sql, finances, monthly_income, user["id"])

    balances = (await horizon(api, user["headers"]))["balances"]

    # Same projection of the dashboard (no expense history, so no variable expenses):
    # 1500 € today, the rent takes 650 € on its day, the salary adds 1400 €.
    assert balances[day(0)] == Decimal("1500.00")
    assert balances[day(5)] == balances[day(4)] - Decimal("650.00") == Decimal("850.00")
    assert balances[day(17)] == balances[day(16)] + Decimal("1400.00") == Decimal("2250.00")


async def test_goal_allocations_and_installments_are_shown(api, user, sql, finances):
    category = await finances(user["id"], balance="1500", buffer="300", on=day(0))
    goal = await api.post(
        "/api/v1/goals",
        json={
            "name": "Vacanze",
            "target_amount": "600.00",
            "installment_frequency": "monthly",
            "installment_amount": "50.00",
            "deadline": day(300).isoformat(),
        },
        headers=user["headers"],
    )
    assert goal.status_code == 201, goal.text
    first = (
        await sql(
            "SELECT first_occurrence_date FROM recurring_rule WHERE id_goal = :g",
            g=goal.json()["data"]["id_goal"],
        )
    )[0][0]
    await rule(
        sql,
        user["id"],
        category,
        "Rata TV",
        "expense",
        "51.66",
        day(3),
        is_installment=True,
        end_date=day(200),
    )

    calendar = await horizon(api, user["headers"])

    saving = calendar["days"][first.isoformat()]["entries"]
    assert [(e["name"], e["type"], e["amount"]) for e in saving] == [
        ("Accantonamento: Vacanze", "saving", "50.00")
    ]
    assert calendar["days"][first.isoformat()]["total_saving"] == "50.00"
    rate = calendar["days"][day(3).isoformat()]["entries"][0]
    assert (rate["name"], rate["is_installment"]) == ("Rata TV", True)


async def test_suspended_rules_and_cancelled_movements_are_hidden(
    api, user, sql, finances, monthly_income
):
    category = await gilberto(sql, finances, monthly_income, user["id"])
    suspended = await rule(sql, user["id"], category, "Palestra", "expense", "40", day(6))
    await sql(
        "UPDATE recurring_rule SET status = 'suspended' WHERE id_recurring_rule = :r", r=suspended
    )
    await planned(sql, user["id"], category, "Concerto", "80", day(8), status="cancelled")

    calendar = await horizon(api, user["headers"])

    assert names(calendar, day(6)) == [] and names(calendar, day(8)) == []


async def test_month_outside_the_horizon_is_empty(api, user, sql, finances, monthly_income):
    await gilberto(sql, finances, monthly_income, user["id"])

    response = await api.get(
        CALENDAR, params={"month": month_of(day(400))}, headers=user["headers"]
    )

    data = response.json()["data"]
    assert response.status_code == 200
    assert (data["days"], data["daily_balances"]) == ([], [])
    assert (data["total_income"], data["total_expense"], data["total_saving"]) == (
        "0.00",
        "0.00",
        "0.00",
    )


async def test_horizon_of_the_financial_profile(api, user, sql, finances):
    await finances(user["id"], balance="1500", buffer="300", on=day(0), horizon=90)

    response = await api.get(CALENDAR, params={"month": month_of(day(0))}, headers=user["headers"])

    assert response.json()["data"]["horizon_end"] == day(89).isoformat()


async def test_without_initial_balance_movements_are_shown_with_the_reason(api, user, sql):
    category = (
        await sql(
            "SELECT id_category FROM category "
            "WHERE is_default AND type IN ('expense', 'both') LIMIT 1"
        )
    )[0][0]
    await rule(sql, user["id"], category, "Affitto", "expense", "650", day(5))

    calendar = await horizon(api, user["headers"])

    assert names(calendar, day(5)) == ["Affitto"]
    assert calendar["balances"] == {}
    assert calendar["months"][0]["forecast_unavailable_reason"]


async def test_movements_of_other_users_are_not_shown(api, user, sql, finances, monthly_income):
    """RNF_SE_3: each user reads only his own data."""
    await finances(user["id"], balance="1500", buffer="300", on=day(0))
    other = registration()
    created = await api.post("/api/v1/auth/register", json=other)
    other_id = created.json()["data"]["id_user"]
    await gilberto(sql, finances, monthly_income, other_id)

    calendar = await horizon(api, user["headers"])

    assert calendar["days"] == {}
    login = await api.post(
        "/api/v1/auth/login", json={"email": other["email"], "password": PASSWORD}
    )
    other_headers = {"Authorization": f"Bearer {login.json()['data']['access_token']}"}
    assert names(await horizon(api, other_headers), day(5)) == ["Affitto"]


@pytest.mark.parametrize("month", ["2026-13", "2026-00", "2026-1", "26-01", "0000-05", "maggio"])
async def test_invalid_month_is_rejected(api, user, month):
    response = await api.get(CALENDAR, params={"month": month}, headers=user["headers"])

    assert response.status_code == 422


async def test_month_is_required(api, user):
    assert (await api.get(CALENDAR, headers=user["headers"])).status_code == 422


async def test_login_is_required(api):
    response = await api.get(CALENDAR, params={"month": month_of(day(0))})

    assert response.status_code == 401
