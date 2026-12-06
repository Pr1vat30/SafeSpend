"""Preview of a recurring rule before saving it (RF_CF_2, SDD 4.3 previewImpact, RNF_AF_1)."""

from tests.simulation.conftest import day

RULES = "/api/v1/recurring-rules"


def rule(category: int, amount: str, **overrides) -> dict:
    body = {
        "name": "Palestra",
        "type": "expense",
        "amount": amount,
        "id_category": category,
        "frequency": "monthly",
        "first_occurrence_date": day(10).isoformat(),
    }
    body.update(overrides)
    return body


# TC_5.2.1 - TF01
async def test_sustainable_new_rule(api, user, sql, finances):
    category = await finances(user["id"], balance="1000", buffer="300", on=day(0))

    response = await api.post(
        f"{RULES}/preview", json=rule(category, "50"), headers=user["headers"]
    )

    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert (data["safe_to_spend_before"], data["safe_to_spend_after"]) == ("700.00", "650.00")
    assert (data["risk_level_after"], data["needs_confirmation"]) == ("Sostenibile", False)
    assert await sql("SELECT 1 FROM recurring_rule WHERE id_user = :u", u=user["id"]) == []


# TC_5.2.2 - TF02
async def test_risky_new_rule_needs_confirmation(api, user, finances):
    category = await finances(user["id"], balance="1000", buffer="300", on=day(0))

    response = await api.post(
        f"{RULES}/preview", json=rule(category, "800"), headers=user["headers"]
    )

    data = response.json()["data"]
    assert (data["risk_level_after"], data["needs_confirmation"]) == ("Attenzione", True)
    assert data["critical_date_after"] == day(10).isoformat()


# TC_5.2.3 - TF03
async def test_preview_of_a_new_amount(api, user, finances):
    category = await finances(user["id"], balance="1000", buffer="300", on=day(0))
    created = await api.post(RULES, json=rule(category, "50"), headers=user["headers"])
    rule_id = created.json()["data"]["id_recurring_rule"]

    response = await api.post(
        f"{RULES}/{rule_id}/preview", json={"amount": "1100"}, headers=user["headers"]
    )

    data = response.json()["data"]
    assert (data["safe_to_spend_before"], data["risk_level_after"]) == ("650.00", "Critico")
    assert data["minimum_balance_after"] == "-100.00"


# TC_5.2.4 - TF04
async def test_preview_validates_like_the_save(api, user, finances):
    category = await finances(user["id"], balance="1000", buffer="300", on=day(0))
    past = rule(category, "50", first_occurrence_date=day(-1).isoformat())

    response = await api.post(f"{RULES}/preview", json=past, headers=user["headers"])

    assert response.status_code == 400


# TC_5.2.5 - TF05
async def test_preview_needs_the_initial_balance(api, user, sql):
    rows = await sql("SELECT id_category FROM category WHERE is_default AND type = 'expense'")

    response = await api.post(
        f"{RULES}/preview", json=rule(rows[0][0], "50"), headers=user["headers"]
    )

    assert response.status_code == 409
