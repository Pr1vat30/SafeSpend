"""Tests for transaction `origin='ocr'` validation and immutability on update."""

from tests.transaction.helpers import headers, payload

URL = "/api/v1/transactions"


async def test_create_transaction_with_ocr_origin(db_client, user_id, default_ids):
    category = default_ids[("Alimentari", "expense")]
    response = await db_client.post(
        URL,
        json=payload(category, origin="ocr"),
        headers=headers(user_id),
    )
    assert response.status_code == 201, response.text
    assert response.json()["data"]["origin"] == "ocr"


async def test_create_transaction_rejects_reconciliation_origin(db_client, user_id, default_ids):
    category = default_ids[("Alimentari", "expense")]
    response = await db_client.post(
        URL,
        json=payload(category, origin="reconciliation"),
        headers=headers(user_id),
    )
    assert response.status_code == 422
    assert response.json()["success"] is False


async def test_update_transaction_does_not_change_origin(db_client, user_id, default_ids):
    category = default_ids[("Casa", "expense")]
    created = await db_client.post(
        URL,
        json=payload(category),
        headers=headers(user_id),
    )
    assert created.status_code == 201, created.text
    tx = created.json()["data"]
    assert tx["origin"] == "manual"

    updated = await db_client.put(
        f"{URL}/{tx['id_transaction']}",
        json=payload(category, amount="50.00", origin="ocr"),
        headers=headers(user_id),
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["data"]["origin"] == "manual"
