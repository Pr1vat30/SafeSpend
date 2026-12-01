"""Recurring rules endpoints (RF_CF_2): create, list, edit, suspend/resume, delete, isolation."""

from decimal import Decimal

from tests.transaction.helpers import days_ago, headers

URL = "/api/v1/recurring-rules"


def rule_body(category_id: int, **overrides) -> dict:
    body = {
        "name": "Palestra",
        "type": "expense",
        "amount": "50.00",
        "id_category": category_id,
        "frequency": "monthly",
        "first_occurrence_date": days_ago(-7),
        "end_date": days_ago(-370),
    }
    body.update(overrides)
    return body


async def create(client, user, body):
    response = await client.post(URL, json=body, headers=headers(user))
    assert response.status_code == 201, response.text
    return response.json()["data"]


async def test_requires_a_user(db_client):
    response = await db_client.get(URL)
    assert response.status_code == 401
    assert response.json()["success"] is False


async def test_create_rule(db_client, user_id, default_ids):
    data = await create(db_client, user_id, rule_body(default_ids[("Casa", "expense")]))
    assert data["name"] == "Palestra"
    assert Decimal(data["amount"]) == Decimal("50.00")
    assert data["status"] == "active"
    assert data["last_processed_occurrence_date"] is None


async def test_create_without_end_date(db_client, user_id, default_ids):
    body = rule_body(default_ids[("Stipendio", "income")], type="income", end_date=None)
    data = await create(db_client, user_id, body)
    assert data["type"] == "income"
    assert data["end_date"] is None


async def test_invalid_amount_is_rejected(db_client, user_id, default_ids):
    category = default_ids[("Casa", "expense")]
    for amount in ("0", "-5", "10.005"):
        response = await db_client.post(
            URL, json=rule_body(category, amount=amount), headers=headers(user_id)
        )
        assert response.status_code == 422


async def test_unknown_frequency_and_saving_type_are_rejected(db_client, user_id, default_ids):
    category = default_ids[("Casa", "expense")]
    for overrides in ({"frequency": "daily"}, {"type": "saving"}):
        response = await db_client.post(
            URL, json=rule_body(category, **overrides), headers=headers(user_id)
        )
        assert response.status_code == 422


async def test_first_occurrence_in_the_past_is_rejected(db_client, user_id, default_ids):
    body = rule_body(default_ids[("Casa", "expense")], first_occurrence_date=days_ago(1))
    response = await db_client.post(URL, json=body, headers=headers(user_id))
    assert response.status_code == 400
    assert response.json()["success"] is False


async def test_end_date_not_after_first_is_rejected(db_client, user_id, default_ids):
    body = rule_body(
        default_ids[("Casa", "expense")], first_occurrence_date=days_ago(-7), end_date=days_ago(-7)
    )
    response = await db_client.post(URL, json=body, headers=headers(user_id))
    assert response.status_code == 400


async def test_category_must_exist_and_match_the_type(db_client, user_id, default_ids):
    unknown = await db_client.post(URL, json=rule_body(999999), headers=headers(user_id))
    assert unknown.status_code == 404

    wrong_type = rule_body(default_ids[("Stipendio", "income")], type="expense")
    response = await db_client.post(URL, json=wrong_type, headers=headers(user_id))
    assert response.status_code == 400


async def test_list_returns_only_own_rules_and_filters_by_status(
    db_client, user_id, other_user_id, default_ids
):
    category = default_ids[("Casa", "expense")]
    first = await create(db_client, user_id, rule_body(category, name="Affitto"))
    await create(db_client, user_id, rule_body(category, name="Palestra"))
    await create(db_client, other_user_id, rule_body(category, name="Di un altro"))
    await db_client.post(f"{URL}/{first['id_recurring_rule']}/suspend", headers=headers(user_id))

    everything = await db_client.get(URL, headers=headers(user_id))
    assert sorted(r["name"] for r in everything.json()["data"]) == ["Affitto", "Palestra"]

    suspended = await db_client.get(URL, params={"status": "suspended"}, headers=headers(user_id))
    assert [r["name"] for r in suspended.json()["data"]] == ["Affitto"]


async def test_get_rule_of_another_user_is_not_found(
    db_client, user_id, other_user_id, default_ids
):
    data = await create(db_client, user_id, rule_body(default_ids[("Casa", "expense")]))
    url = f"{URL}/{data['id_recurring_rule']}"
    assert (await db_client.get(url, headers=headers(other_user_id))).status_code == 404
    patch = await db_client.patch(url, json={"name": "Hack"}, headers=headers(other_user_id))
    assert patch.status_code == 404
    assert (await db_client.delete(url, headers=headers(other_user_id))).status_code == 404
    assert (await db_client.get(url, headers=headers(user_id))).status_code == 200


async def test_update_amount_and_remove_end_date(db_client, user_id, default_ids):
    data = await create(db_client, user_id, rule_body(default_ids[("Casa", "expense")]))
    url = f"{URL}/{data['id_recurring_rule']}"
    response = await db_client.patch(
        url, json={"amount": "60.00", "end_date": None}, headers=headers(user_id)
    )
    assert response.status_code == 200
    updated = response.json()["data"]
    assert Decimal(updated["amount"]) == Decimal("60.00")
    assert updated["end_date"] is None
    assert updated["name"] == "Palestra"


async def test_update_with_null_required_field_is_rejected(db_client, user_id, default_ids):
    data = await create(db_client, user_id, rule_body(default_ids[("Casa", "expense")]))
    response = await db_client.patch(
        f"{URL}/{data['id_recurring_rule']}", json={"amount": None}, headers=headers(user_id)
    )
    assert response.status_code == 422


async def test_suspend_and_resume(db_client, user_id, default_ids):
    data = await create(db_client, user_id, rule_body(default_ids[("Casa", "expense")]))
    url = f"{URL}/{data['id_recurring_rule']}"
    suspended = await db_client.post(f"{url}/suspend", headers=headers(user_id))
    assert suspended.json()["data"]["status"] == "suspended"
    resumed = await db_client.post(f"{url}/resume", headers=headers(user_id))
    assert resumed.json()["data"]["status"] == "active"


async def test_invalid_state_transitions_give_conflict(db_client, user_id, default_ids):
    data = await create(db_client, user_id, rule_body(default_ids[("Casa", "expense")]))
    url = f"{URL}/{data['id_recurring_rule']}"
    assert (await db_client.post(f"{url}/resume", headers=headers(user_id))).status_code == 409
    await db_client.post(f"{url}/suspend", headers=headers(user_id))
    assert (await db_client.post(f"{url}/suspend", headers=headers(user_id))).status_code == 409


async def test_delete_removes_the_rule(db_client, user_id, default_ids):
    data = await create(db_client, user_id, rule_body(default_ids[("Casa", "expense")]))
    url = f"{URL}/{data['id_recurring_rule']}"
    deleted = await db_client.delete(url, headers=headers(user_id))
    assert deleted.status_code == 200
    assert deleted.json()["data"] is None
    assert (await db_client.get(url, headers=headers(user_id))).status_code == 404
