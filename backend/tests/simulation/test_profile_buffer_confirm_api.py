"""RF_CF_3: a Safety Buffer that brings STS to zero needs the user's confirmation."""

from tests.simulation.conftest import day

PROFILE = "/api/v1/profile"


async def test_buffer_that_zeroes_sts_needs_confirmation(api, user, sql, finances):
    await finances(user["id"], balance="1000", buffer="300", on=day(0))

    refused = await api.patch(PROFILE, json={"safety_buffer": "1000"}, headers=user["headers"])
    assert refused.status_code == 409
    rows = await sql("SELECT safety_buffer FROM financial_profile WHERE id_user = :u", u=user["id"])
    assert str(rows[0][0]) == "300.00"

    confirmed = await api.patch(
        PROFILE,
        json={"safety_buffer": "1000", "confirm_zero_sts": True},
        headers=user["headers"],
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["data"]["financial_profile"]["safety_buffer"] == "1000.00"


async def test_buffer_that_keeps_sts_is_saved_directly(api, user, finances):
    await finances(user["id"], balance="1000", buffer="300", on=day(0))

    response = await api.patch(PROFILE, json={"safety_buffer": "500"}, headers=user["headers"])

    assert response.status_code == 200


async def test_without_initial_balance_no_confirmation(api, user):
    response = await api.patch(PROFILE, json={"safety_buffer": "5000"}, headers=user["headers"])

    assert response.status_code == 200
