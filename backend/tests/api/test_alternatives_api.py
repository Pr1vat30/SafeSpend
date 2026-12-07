from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient

from app.api.controller.profile.dependencies import get_current_user
from app.api.controller.simulation.simulation_controller import get_alternative_simulator
from app.api.dto.cashflow.schema import DailyBalanceRead, ProjectionRead
from app.api.dto.simulation.schema import (
    AlternativesRead,
    AlternativesRequest,
    PaymentOptionRead,
)
from app.main import app


def _sample_alternatives_read(req: AlternativesRequest) -> AlternativesRead:
    proj = ProjectionRead(
        daily_balances=[
            DailyBalanceRead(
                date=req.expense_date,
                balance=Decimal("900.00"),
            )
        ],
        minimum_balance=Decimal("900.00"),
        critical_date=req.expense_date,
        safe_to_spend=Decimal("400.00"),
        daily_safe_to_spend=Decimal("20.00"),
        risk_level="Sostenibile",
    )
    return AlternativesRead(
        expense=req,
        options=[
            PaymentOptionRead(
                mode="immediate",
                payment_date=req.expense_date,
                installments=None,
                installment_amount=None,
                taeg=None,
                total_cost=req.amount,
                minimum_balance=Decimal("900.00"),
                critical_date=req.expense_date,
                risk_level="Sostenibile",
                active_installments_in_month=Decimal("0.00"),
                projection=proj,
            ),
            PaymentOptionRead(
                mode="installments",
                payment_date=req.expense_date,
                installments=req.installments or 6,
                installment_amount=Decimal("205.00"),
                taeg=req.taeg if req.taeg is not None else Decimal("5.00"),
                total_cost=Decimal("1230.00"),
                minimum_balance=Decimal("1050.00"),
                critical_date=req.expense_date,
                risk_level="Sostenibile",
                active_installments_in_month=Decimal("205.00"),
                projection=proj,
            ),
        ],
        best_mode="installments",
    )


@pytest.mark.asyncio
async def test_simulate_alternatives_endpoint_success(client: AsyncClient) -> None:
    target_date = (date.today() + timedelta(days=5)).isoformat()
    payload = {
        "amount": "1200.00",
        "expense_date": target_date,
        "id_category": 1,
        "postpone_to_next_income": True,
        "installments": 6,
        "taeg": "5.00",
    }

    mock_simulator = AsyncMock()
    mock_simulator.compare_alternatives.side_effect = lambda _user_id, body, _today: (
        _sample_alternatives_read(body)
    )

    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id_user=1)
    app.dependency_overrides[get_alternative_simulator] = lambda: mock_simulator
    try:
        response = await client.post("/api/v1/simulation/alternatives", json=payload)
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_alternative_simulator, None)

    assert response.status_code == 200
    body = response.json()
    data = body["data"]
    assert data["best_mode"] == "installments"
    assert len(data["options"]) == 2
    assert Decimal(str(data["expense"]["amount"])) == Decimal("1200.00")


@pytest.mark.asyncio
async def test_simulate_alternatives_validation_error(client: AsyncClient) -> None:
    payload = {
        "amount": "-50.00",
        "expense_date": date.today().isoformat(),
        "id_category": 1,
    }

    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id_user=1)
    try:
        response = await client.post("/api/v1/simulation/alternatives", json=payload)
    finally:
        app.dependency_overrides.pop(get_current_user, None)

    assert response.status_code == 422
