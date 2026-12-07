"""The assistant's alternatives come from the Alternative Simulator (RF_PRE_5, RF_PRE_3), on
PostgreSQL with the data of the scenario SC_RF_PRE_3."""

from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.controller.assistant.dependencies import get_financial_data
from app.service.assistant.financial_data import AlternativesRequest
from tests.simulation.conftest import day
from tests.simulation.test_alternatives_api import gilberto


async def test_assistant_compares_the_modes_with_the_engine(
    user, sql, finances, monthly_income, engine
):
    await gilberto(sql, finances, monthly_income, user["id"])
    sessions = async_sessionmaker(bind=engine, expire_on_commit=False, class_=AsyncSession)

    async with sessions() as session:
        data = get_financial_data(session)
        comparison = await data.compare_alternatives(
            user["id"],
            day(0),
            AlternativesRequest(Decimal("900"), installments=3, taeg=Decimal("0")),
        )

    outcomes = {o.mode: o for o in comparison.outcomes}
    assert outcomes["immediate"].projection.risk_level == "Critico"
    assert outcomes["postponed"].purchase_date == day(17)  # next income
    assert outcomes["installments"].monthly_installment == Decimal("300.00")
    assert comparison.highest_minimum_mode == "postponed"
    assert await sql("SELECT 1 FROM planned_transaction WHERE id_user = :u", u=user["id"]) == []
