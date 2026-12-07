"""Unit testing e Category Partition di EngineFinancialData (TCS, SS7, TC_7.4.x-TC_7.6.x)
UC_RF_PRE_5 - SS7 (RF_PRE_5, RF_PRE_2, RF_PRE_3, RNF_AF_1)

Ogni caso è identificato dal Test Case ID della Test Case Specification; categorie, scelte,
vincoli e test frame sono nel Test Plan (Unit Test Cases → SS7 → EngineFinancialData):
TC_7.4 situation, TC_7.5 simulate_expense, TC_7.6 compare_alternatives. Cash Flow Engine,
What-if Simulator e Alternative Simulator sono sostituiti dagli stub di
tests/assistant/test_engine_data.py, dove sono anche gli altri test dell'adattatore.
"""

from datetime import date
from decimal import Decimal

import pytest

from app.core.exceptions import ConflictError
from app.service.assistant.financial_data import (
    AlternativesRequest,
    FinancialDataUnavailableError,
    ProjectionSummary,
)
from app.service.cashflow.cashflow_service import CashFlowResult, HypotheticalExpense
from tests.assistant.test_engine_data import (
    DENTIST,
    GOAL,
    GYM,
    HORIZON_END,
    REFUND,
    RENT,
    SALARY,
    SETUP_MISSING,
    FakeCashFlow,
    FakeReader,
    FakeSimulator,
    StubAlternativeSimulator,
    adapter,
    option,
    projection,
    with_simulator,
)

TODAY = date(2026, 11, 20)
NEXT_INCOME = date(2026, 11, 27)
CRITICAL = date(2026, 11, 30)
D = Decimal


def tc(code: str):
    return pytest.mark.parametrize("tc", [pytest.param(None, id=code)])


class TestEngineFinancialData:
    """Test Driver per EngineFinancialData (situation, simulate_expense, compare_alternatives)."""

    @tc("TC_7.4.1")
    async def test_situation_projection_available(self, tc):
        result = CashFlowResult(
            projection("780.00", "480.00", "Sostenibile"),
            D("300.00"),
            [DENTIST, REFUND],
            [SALARY, RENT, GOAL, GYM],
        )
        reader = FakeReader([SALARY])
        cashflow = FakeCashFlow(result)
        dao, data = adapter(reader, cashflow)

        situation = await data.situation(7, TODAY)

        assert dao.reads == 1
        assert cashflow.calls == [(7, TODAY, reader)]
        assert situation.balance_today == D("1450.00")
        assert situation.projection == ProjectionSummary(
            D("780.00"), CRITICAL, D("480.00"), "Sostenibile"
        )
        assert situation.safety_buffer == D("300.00")
        assert situation.horizon_end_date == HORIZON_END
        assert situation.next_income_date == NEXT_INCOME
        # Dentista 150 + affitto 600 + accantonamento 100; palestra di oggi già registrata,
        # la prossima oltre l'orizzonte; stipendio e rimborso sono entrate.
        assert situation.upcoming_outflows_total == D("850.00")

    @tc("TC_7.4.2")
    async def test_situation_projection_not_available(self, tc):
        _, data = adapter(FakeReader([]), FakeCashFlow(error=SETUP_MISSING))

        with pytest.raises(ConflictError, match="saldo iniziale"):
            await data.situation(7, TODAY)

    @tc("TC_7.5.1")
    async def test_simulate_expense_accepted(self, tc):
        before = projection("780.00", "480.00", "Sostenibile")
        after = projection("180.00", "0.00", "Attenzione")
        reader = FakeReader([SALARY])
        simulator = FakeSimulator(before, after)
        dao, data = adapter(reader, simulator=simulator)

        simulation = await data.simulate_expense(7, TODAY, D("600.00"), TODAY)

        scenario = HypotheticalExpense(expense_date=TODAY, amount=D("600.00"))
        assert dao.reads == 1
        assert simulator.calls == [(7, TODAY, None, reader), (7, TODAY, scenario, reader)]
        assert simulator.discarded == [scenario]
        assert simulation.before.minimum_balance == D("780.00")
        assert simulation.after == ProjectionSummary(D("180.00"), CRITICAL, D("0.00"), "Attenzione")
        assert simulation.buffer_shortfall == D("120.00")
        assert simulation.next_income_date == NEXT_INCOME

    @tc("TC_7.5.2")
    async def test_simulate_expense_rejected(self, tc):
        error = ValueError("La data della spesa ipotetica deve rientrare nell'orizzonte.")
        _, data = adapter(FakeReader([]), simulator=FakeSimulator(error=error))

        with pytest.raises(ValueError, match="orizzonte"):
            await data.simulate_expense(7, TODAY, D("600.00"), date(2027, 6, 1))

    @tc("TC_7.6.1")
    async def test_compare_alternatives_postponed_to_the_next_income(self, tc):
        simulator = StubAlternativeSimulator(
            [
                option("immediate", TODAY, "180.00", "600.00"),
                option("postponed", NEXT_INCOME, "540.00", "600.00"),
            ]
        )

        result = await with_simulator(simulator).compare_alternatives(
            7, TODAY, AlternativesRequest(D("600.00"))
        )

        ((id_user, data, today, check_category),) = simulator.calls
        assert (id_user, today, check_category) == (7, TODAY, False)
        assert data.expense_date == TODAY
        assert data.postponed_date is None and data.postpone_to_next_income is True
        assert [(o.mode, o.purchase_date) for o in result.outcomes] == [
            ("immediate", TODAY),
            ("postponed", NEXT_INCOME),
        ]
        assert result.outcomes[1].projection == ProjectionSummary(
            D("540.00"), CRITICAL, D("0.00"), "Attenzione"
        )
        assert result.highest_minimum_mode == "postponed"

    @tc("TC_7.6.2")
    async def test_compare_alternatives_date_and_installments(self, tc):
        postponed = date(2026, 12, 5)
        simulator = StubAlternativeSimulator(
            [
                option("immediate", TODAY, "180.00", "600.00"),
                option("postponed", postponed, "500.00", "600.00"),
                option(
                    "installments",
                    TODAY,
                    "700.00",
                    "619.92",
                    installments=12,
                    installment_amount=D("51.66"),
                    taeg=D("5.90"),
                ),
            ]
        )
        request = AlternativesRequest(D("600.00"), postponed, 12, D("5.90"))

        result = await with_simulator(simulator).compare_alternatives(7, TODAY, request)

        data = simulator.calls[0][1]
        assert data.postponed_date == postponed and data.postpone_to_next_income is False
        assert (data.installments, data.taeg) == (12, D("5.90"))
        rates = result.outcomes[2]
        assert (rates.installments, rates.monthly_installment, rates.taeg) == (
            12,
            D("51.66"),
            D("5.90"),
        )
        assert rates.total_cost == D("619.92")
        assert result.highest_minimum_mode == "installments"

    @tc("TC_7.6.3")
    async def test_compare_alternatives_simulator_not_configured(self, tc):
        dao, data = adapter(FakeReader([]))

        with pytest.raises(FinancialDataUnavailableError):
            await data.compare_alternatives(7, TODAY, AlternativesRequest(D("600.00")))
        assert dao.reads == 0
