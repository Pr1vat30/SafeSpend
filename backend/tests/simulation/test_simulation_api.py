"""API tests of the What-if simulation (UC_RF_PRE_2, RF_PRE_2, RF_PRE_4, RNF_AF_1, RNF_PR_1)."""

import time

from tests.simulation.conftest import day

CONTEXT = "/api/v1/simulation"
WHAT_IF = "/api/v1/simulation/what-if"


def body(category: int, amount: str = "50", offset: int = 1) -> dict:
    return {"amount": amount, "expense_date": day(offset).isoformat(), "id_category": category}


async def test_context_shows_balance_sts_buffer_and_allowed_dates(api, user, finances):
    await finances(user["id"], balance="500", buffer="300", on=day(0))

    response = await api.get(CONTEXT, headers=user["headers"])

    assert response.status_code == 200
    data = response.json()["data"]
    assert (data["reconciled_balance"], data["safety_buffer"]) == ("500.00", "300.00")
    assert data["safe_to_spend"] == "200.00"
    assert data["horizon_start"] == day(0).isoformat()
    assert data["horizon_end"] == day(29).isoformat()
    assert "non consulenza finanziaria" in data["disclaimer"]


async def test_sustainable_expense(api, user, finances):
    category = await finances(user["id"], balance="500", buffer="300", on=day(0))

    response = await api.post(WHAT_IF, json=body(category, "50"), headers=user["headers"])

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["risk_level"] == "Sostenibile"
    assert data["minimum_balance"] == "450.00"
    assert data["residual_safe_to_spend"] == "150.00"
    assert data["safe_to_spend_before"] == "200.00"
    assert data["suggest_alternatives"] is False


async def test_attention_when_below_the_safety_buffer(api, user, finances):
    category = await finances(user["id"], balance="500", buffer="300", on=day(0))

    response = await api.post(WHAT_IF, json=body(category, "300", 3), headers=user["headers"])

    data = response.json()["data"]
    assert data["risk_level"] == "Attenzione"  # 200 € >= 0 but < Safety Buffer
    assert data["critical_date"] == day(3).isoformat()
    assert data["residual_safe_to_spend"] == "0.00"
    assert data["suggest_alternatives"] is True  # 7.a2


async def test_critical_when_below_zero(api, user, finances):
    category = await finances(user["id"], balance="500", buffer="300", on=day(0))

    response = await api.post(WHAT_IF, json=body(category, "600.50"), headers=user["headers"])

    data = response.json()["data"]
    assert data["risk_level"] == "Critico"
    assert data["minimum_balance"] == "-100.50"
    assert data["suggest_alternatives"] is True


async def test_simulation_writes_nothing(api, user, finances, sql):
    """RNF_AF_1: no row is created, modified or deleted."""
    category = await finances(user["id"], balance="500", buffer="300", on=day(0))
    tables = [
        row[0] for row in await sql("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
    ]

    async def snapshot():
        state = {}
        for table in tables:
            rows = await sql(
                "SELECT md5(coalesce(string_agg(t::text, '|' ORDER BY t::text), '')) "
                f"FROM {table} t"
            )
            state[table] = rows[0][0]
        return state

    before = await snapshot()
    for amount, offset in (("50", 1), ("300", 3), ("600", 0)):
        response = await api.post(
            WHAT_IF, json=body(category, amount, offset), headers=user["headers"]
        )
        assert response.status_code == 200
    assert await snapshot() == before


async def test_invalid_amounts_are_rejected(api, user, finances):
    category = await finances(user["id"], balance="500", buffer="300", on=day(0))

    for amount in ("0", "-5", "10.123", "abc"):
        response = await api.post(WHAT_IF, json=body(category, amount), headers=user["headers"])
        assert response.status_code == 422, amount


async def test_date_outside_the_horizon_is_rejected(api, user, finances):
    category = await finances(user["id"], balance="500", buffer="300", on=day(0), horizon=60)

    assert (
        await api.post(WHAT_IF, json=body(category, offset=59), headers=user["headers"])
    ).is_success
    for offset in (-1, 60):
        response = await api.post(
            WHAT_IF, json=body(category, offset=offset), headers=user["headers"]
        )
        assert response.status_code == 422
        assert (
            response.json()["error"]
            == "La data deve essere compresa tra oggi e la fine dell'orizzonte"
        )


async def test_category_must_be_an_expense_category_of_the_user(api, user, finances, sql):
    category = await finances(user["id"], balance="500", buffer="300", on=day(0))
    income = (
        await sql(
            "INSERT INTO category (id_user, name, type) VALUES (:id, 'Stipendio', 'income') "
            "RETURNING id_category",
            id=user["id"],
        )
    )[0][0]

    assert (await api.post(WHAT_IF, json=body(category), headers=user["headers"])).is_success
    assert (await api.post(WHAT_IF, json=body(income), headers=user["headers"])).status_code == 404
    assert (
        await api.post(WHAT_IF, json=body(999999999), headers=user["headers"])
    ).status_code == 404


async def test_category_of_another_user_is_not_found(api, user, finances, sql):
    """RNF_SE_3: a resource of another user answers 404."""
    await finances(user["id"], balance="500", buffer="300", on=day(0))
    other = await sql(
        "SELECT id_category FROM category c JOIN _user u USING (id_user) "
        "WHERE u.email LIKE 'test-%@example.com' AND c.id_user <> :id LIMIT 1",
        id=user["id"],
    )
    # Create a second user with its own category if none exists yet
    if not other:
        from tests.profile.conftest import registration

        created = await api.post("/api/v1/auth/register", json=registration())
        other_id = created.json()["data"]["id_user"]
        other = await sql(
            "INSERT INTO category (id_user, name, type) VALUES (:id, 'Svago', 'expense') "
            "RETURNING id_category",
            id=other_id,
        )

    response = await api.post(WHAT_IF, json=body(other[0][0]), headers=user["headers"])
    assert response.status_code == 404


async def test_simulation_needs_the_initial_balance(api, user):
    """RF_AUT_5: without the initial balance STS and simulations are not available."""
    assert (await api.get(CONTEXT, headers=user["headers"])).status_code == 409
    assert (await api.post(WHAT_IF, json=body(1), headers=user["headers"])).status_code == 409


async def test_simulation_needs_authentication(api):
    assert (await api.post(WHAT_IF, json=body(1))).status_code == 401


async def test_simulation_with_90_days_answers_within_2_seconds(
    api, user, finances, monthly_income
):
    """RNF_PR_1."""
    category = await finances(user["id"], balance="1500", buffer="300", on=day(0), horizon=90)
    for first in (day(3), day(10), day(17)):
        await monthly_income(user["id"], category, "100", first)

    start = time.perf_counter()
    response = await api.post(WHAT_IF, json=body(category, "200", 80), headers=user["headers"])
    elapsed = time.perf_counter() - start

    assert response.status_code == 200
    assert len(response.json()["data"]["projection_with_expense"]["daily_balances"]) == 90
    assert elapsed < 2
