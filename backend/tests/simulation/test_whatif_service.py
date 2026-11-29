"""WhatIfSimulator on the RAD scenario SC_RF_PRE_2 (expected values computed by hand).

Gilberto: balance 600 € on 20/11, Safety Buffer 300 €, salary 1.500 € on the 27th of each month.
He simulates a jacket of 180 € on 26/11. RAD: "livello Sostenibile, Saldo Minimo 420 € il giorno
26, STS residuo 120 €". Without the jacket the minimum is 600 € (STS 300 €).
"""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dto.simulation.schema import SimulationRequest
from app.dao.cashflow.cashflow_dao import CashFlowDAO
from app.dao.simulation.simulation_dao import SimulationDAO
from app.service.simulation.whatif_simulator import SimulationInputError, WhatIfSimulator

AS_OF = date(2026, 11, 20)


@pytest.fixture
async def simulator(engine):
    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield WhatIfSimulator(CashFlowDAO(session), SimulationDAO(session))


async def test_rad_scenario_gilberto_jacket(simulator, user, finances, monthly_income):
    category = await finances(user["id"], balance="600", buffer="300", on=AS_OF)
    await monthly_income(user["id"], category, "1500", first=date(2026, 11, 27))

    expense = SimulationRequest(
        amount=Decimal("180"), expense_date=date(2026, 11, 26), id_category=category
    )
    result = await simulator.submit_simulation(user["id"], expense, AS_OF)

    assert result.minimum_balance == Decimal("420")
    assert result.critical_date == date(2026, 11, 26)
    assert result.residual_safe_to_spend == Decimal("120")
    assert result.risk_level == "Sostenibile"
    assert result.suggest_alternatives is False
    # Without the jacket
    assert result.safe_to_spend_before == Decimal("300")
    assert result.projection_without_expense.minimum_balance == Decimal("600")
    # The two projections differ only from the day of the expense
    with_days = result.projection_with_expense.daily_balances
    without_days = result.projection_without_expense.daily_balances
    assert len(with_days) == len(without_days) == 30
    for with_day, without_day in zip(with_days, without_days, strict=True):
        expected_gap = Decimal("180") if with_day.date >= date(2026, 11, 26) else Decimal("0")
        assert without_day.balance - with_day.balance == expected_gap


async def test_date_boundaries_of_the_horizon(simulator, user, finances):
    category = await finances(user["id"], balance="600", buffer="300", on=AS_OF)

    def request(day: date) -> SimulationRequest:
        return SimulationRequest(amount=Decimal("10"), expense_date=day, id_category=category)

    # Valid: first and last day of the 30-day horizon (20/11 → 19/12)
    for valid in (AS_OF, date(2026, 12, 19)):
        assert await simulator.submit_simulation(user["id"], request(valid), AS_OF)
    # Invalid: the day before today and the day after the horizon
    for invalid in (date(2026, 11, 19), date(2026, 12, 20)):
        with pytest.raises(SimulationInputError):
            await simulator.submit_simulation(user["id"], request(invalid), AS_OF)
