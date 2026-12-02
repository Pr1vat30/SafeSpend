"""Planned transactions endpoints (RF_CF_6): CRUD, 24-month limit, confirmation of incomes."""

from datetime import timedelta
from decimal import Decimal

from sqlalchemy import text

from app.service.profile.profile_service import today_rome
from tests.transaction.helpers import days_ago, headers

URL = "/api/v1/planned-transactions"


def planned_body(category_id: int, **overrides) -> dict:
    body = {
        "name": "Dentista",
        "type": "expense",
        "amount": "300.00",
        "id_category": category_id,
        "planned_date": days_ago(-18),
        "description": "Cura già prenotata",
    }
    body.update(overrides)
    return body


async def create(client, user, body):
    response = await client.post(URL, json=body, headers=headers(user))
    assert response.status_code == 201, response.text
    return response.json()["data"]


async def pending_income(db_session, user, category_id) -> int:
    """An income whose date has passed without confirmation, as the Scheduler leaves it."""
    result = await db_session.execute(
        text(
            "INSERT INTO planned_transaction (id_user, id_category, name, type, amount,"
            " planned_date, status) VALUES (:u, :c, 'Fattura', 'income', 2000.00, :d,"
            " 'pending_confirmation') RETURNING id_planned_transaction"
        ),
        {"u": user, "c": category_id, "d": today_rome() - timedelta(days=1)},
    )
    return result.scalar_one()


async def count_transactions(db_session, planned_id: int) -> int:
    result = await db_session.execute(
        text('SELECT count(*) FROM "transaction" WHERE id_planned_transaction = :p'),
        {"p": planned_id},
    )
    return result.scalar_one()


async def test_requires_a_user(db_client):
    response = await db_client.get(URL)
    assert response.status_code == 401
    assert response.json()["success"] is False


async def test_create_scenario_sc_rf_cf_6_dentist(db_client, user_id, default_ids):
    """Chiara books a 300 EUR dentist visit (category Salute) for a future date."""
    data = await create(db_client, user_id, planned_body(default_ids[("Salute", "expense")]))
    assert data["name"] == "Dentista"
    assert Decimal(data["amount"]) == Decimal("300.00")
    assert data["status"] == "planned"
    assert data["origin"] == "manual"


async def test_create_today_and_24_months_limit(db_client, user_id, default_ids):
    category = default_ids[("Casa", "expense")]
    await create(db_client, user_id, planned_body(category, planned_date=days_ago(0)))
    too_far = planned_body(category, planned_date=days_ago(-800))
    response = await db_client.post(URL, json=too_far, headers=headers(user_id))
    assert response.status_code == 400


async def test_date_in_the_past_is_rejected(db_client, user_id, default_ids):
    body = planned_body(default_ids[("Casa", "expense")], planned_date=days_ago(1))
    response = await db_client.post(URL, json=body, headers=headers(user_id))
    assert response.status_code == 400
    assert response.json()["success"] is False


async def test_invalid_amount_is_rejected(db_client, user_id, default_ids):
    category = default_ids[("Casa", "expense")]
    for amount in ("0", "-5", "1.234"):
        response = await db_client.post(
            URL, json=planned_body(category, amount=amount), headers=headers(user_id)
        )
        assert response.status_code == 422


async def test_category_must_exist_and_match_the_type(db_client, user_id, default_ids):
    unknown = await db_client.post(URL, json=planned_body(999999), headers=headers(user_id))
    assert unknown.status_code == 404

    wrong_type = planned_body(default_ids[("Stipendio", "income")], type="expense")
    response = await db_client.post(URL, json=wrong_type, headers=headers(user_id))
    assert response.status_code == 400


async def test_get_of_another_user_is_not_found(db_client, user_id, other_user_id, default_ids):
    data = await create(db_client, user_id, planned_body(default_ids[("Salute", "expense")]))
    url = f"{URL}/{data['id_planned_transaction']}"
    assert (await db_client.get(url, headers=headers(other_user_id))).status_code == 404
    assert (await db_client.delete(url, headers=headers(other_user_id))).status_code == 404
    assert (await db_client.get(url, headers=headers(user_id))).status_code == 200


async def test_list_filters_by_type_and_dates(db_client, user_id, other_user_id, default_ids):
    expense = default_ids[("Salute", "expense")]
    income = default_ids[("Stipendio", "income")]
    await create(db_client, user_id, planned_body(expense, name="Dentista"))
    await create(
        db_client,
        user_id,
        planned_body(income, name="Fattura", type="income", planned_date=days_ago(-40)),
    )
    await create(db_client, other_user_id, planned_body(expense, name="Di un altro"))

    everything = await db_client.get(URL, headers=headers(user_id))
    assert sorted(p["name"] for p in everything.json()["data"]) == ["Dentista", "Fattura"]

    incomes = await db_client.get(URL, params={"type": "income"}, headers=headers(user_id))
    assert [p["name"] for p in incomes.json()["data"]] == ["Fattura"]

    soon = await db_client.get(URL, params={"dateTo": days_ago(-30)}, headers=headers(user_id))
    assert [p["name"] for p in soon.json()["data"]] == ["Dentista"]


async def test_update_planned_transaction(db_client, user_id, default_ids):
    data = await create(db_client, user_id, planned_body(default_ids[("Salute", "expense")]))
    url = f"{URL}/{data['id_planned_transaction']}"
    response = await db_client.patch(url, json={"amount": "320.00"}, headers=headers(user_id))
    assert response.status_code == 200
    assert Decimal(response.json()["data"]["amount"]) == Decimal("320.00")
    assert response.json()["data"]["name"] == "Dentista"


async def test_update_with_date_in_the_past_changes_nothing(db_client, user_id, default_ids):
    data = await create(db_client, user_id, planned_body(default_ids[("Salute", "expense")]))
    url = f"{URL}/{data['id_planned_transaction']}"
    response = await db_client.patch(
        url, json={"amount": "999.00", "planned_date": days_ago(5)}, headers=headers(user_id)
    )
    assert response.status_code == 400
    unchanged = await db_client.get(url, headers=headers(user_id))
    assert Decimal(unchanged.json()["data"]["amount"]) == Decimal("300.00")


async def test_cancel_then_edit_or_cancel_again_gives_conflict(db_client, user_id, default_ids):
    data = await create(db_client, user_id, planned_body(default_ids[("Salute", "expense")]))
    url = f"{URL}/{data['id_planned_transaction']}"
    cancelled = await db_client.post(f"{url}/cancel", headers=headers(user_id))
    assert cancelled.json()["data"]["status"] == "cancelled"
    assert (await db_client.post(f"{url}/cancel", headers=headers(user_id))).status_code == 409
    patch = await db_client.patch(url, json={"amount": "1.00"}, headers=headers(user_id))
    assert patch.status_code == 409


async def test_delete_planned_transaction(db_client, user_id, default_ids):
    data = await create(db_client, user_id, planned_body(default_ids[("Salute", "expense")]))
    url = f"{URL}/{data['id_planned_transaction']}"
    deleted = await db_client.delete(url, headers=headers(user_id))
    assert deleted.status_code == 200
    assert (await db_client.get(url, headers=headers(user_id))).status_code == 404


async def test_pending_incomes_list(db_client, db_session, user_id, default_ids):
    income = default_ids[("Stipendio", "income")]
    assert (await db_client.get(f"{URL}/pending-incomes", headers=headers(user_id))).json()[
        "data"
    ] == []
    pending_id = await pending_income(db_session, user_id, income)
    await create(db_client, user_id, planned_body(income, type="income", name="Futura"))
    response = await db_client.get(f"{URL}/pending-incomes", headers=headers(user_id))
    assert [p["id_planned_transaction"] for p in response.json()["data"]] == [pending_id]


async def test_confirm_income_creates_the_transaction(db_client, db_session, user_id, default_ids):
    pending_id = await pending_income(db_session, user_id, default_ids[("Stipendio", "income")])
    response = await db_client.post(
        f"{URL}/{pending_id}/confirm", json={"confirm": True}, headers=headers(user_id)
    )
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "recorded"
    assert await count_transactions(db_session, pending_id) == 1

    again = await db_client.post(
        f"{URL}/{pending_id}/confirm", json={"confirm": True}, headers=headers(user_id)
    )
    assert again.status_code == 409
    assert await count_transactions(db_session, pending_id) == 1


async def test_reject_income_creates_no_transaction(db_client, db_session, user_id, default_ids):
    pending_id = await pending_income(db_session, user_id, default_ids[("Stipendio", "income")])
    response = await db_client.post(
        f"{URL}/{pending_id}/confirm", json={"confirm": False}, headers=headers(user_id)
    )
    assert response.json()["data"]["status"] == "cancelled"
    assert await count_transactions(db_session, pending_id) == 0


async def test_confirm_of_another_user_is_not_found(
    db_client, db_session, user_id, other_user_id, default_ids
):
    pending_id = await pending_income(db_session, user_id, default_ids[("Stipendio", "income")])
    response = await db_client.post(
        f"{URL}/{pending_id}/confirm", json={"confirm": True}, headers=headers(other_user_id)
    )
    assert response.status_code == 404


async def test_confirm_a_planned_expense_gives_conflict(db_client, user_id, default_ids):
    data = await create(db_client, user_id, planned_body(default_ids[("Salute", "expense")]))
    response = await db_client.post(
        f"{URL}/{data['id_planned_transaction']}/confirm",
        json={"confirm": True},
        headers=headers(user_id),
    )
    assert response.status_code == 409


async def test_postpone_pending_income(db_client, db_session, user_id, default_ids):
    pending_id = await pending_income(db_session, user_id, default_ids[("Stipendio", "income")])
    new_date = days_ago(-5)
    response = await db_client.post(
        f"{URL}/{pending_id}/postpone", json={"new_date": new_date}, headers=headers(user_id)
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert (data["status"], data["planned_date"]) == ("planned", new_date)


async def test_postpone_to_the_past_is_rejected(db_client, db_session, user_id, default_ids):
    pending_id = await pending_income(db_session, user_id, default_ids[("Stipendio", "income")])
    response = await db_client.post(
        f"{URL}/{pending_id}/postpone", json={"new_date": days_ago(3)}, headers=headers(user_id)
    )
    assert response.status_code == 400
