"""Unit tests of `EngineFinancialData` (RF_PRE_5): the assistant's values come from the Cash Flow
Engine (SS2) and the What-if Simulator (SS6), which are replaced by stubs.

Category Partition specification (RNF_OP_1):

situation(id_user, today)
  Environment
    projection        available | profile or initial balance missing [error]
    income rules      none [single] | one with an occurrence after today
    outflows          planned expense | planned income (not an outflow) | expense rule
                      | saving rule | income rule (not an outflow)
                      | occurrence already registered by the Scheduler (not counted)
  Test frames
    TF01 values of the projection, next income and total of the outflows
    TF02 no income rule: no next income [single]
    TF03 projection not available [error]: the engine error reaches the tools

simulate_expense(id_user, today, amount, expense_date)
  Environment
    simulator         accepts the expense | rejects date or amount [error]
                      | profile or initial balance missing [error]
  Test frames
    TF04 projection without and with the expense, on the same read of the data
    TF05 the simulator rejects the expense [error]
    TF06 profile or initial balance missing [error]

compare_alternatives(id_user, today, request)
  Environment
    simulator         configured | missing [error]
    postponed_date    missing (next income) | given
    installments      none | number with TAEG
    engine result     options computed | ConflictError [error]
  Test frames
    TF07 Alternative Simulator not configured: FinancialDataUnavailableError [error]
    TF08 postponed to the next income, no instalments   TF09 date and 12 instalments
    TF10 the simulator raises ConflictError [error]

The test cases of the TCS (TC_7.4.x-TC_7.6.x, derived from the Category Partition of the Test
Plan) are in tests/category_partition/test_engine_financial_data.py.
"""

from contextlib import asynccontextmanager
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.api.dto.cashflow.schema import DailyBalanceRead, ProjectionRead
from app.core.exceptions import ConflictError
from app.dao.cashflow.cashflow_dao import PlannedMovement
from app.models.recurring_rule.recurring_rule_model import RecurringRule
from app.service.assistant.engine_data import EngineFinancialData
from app.service.assistant.financial_data import (
    AlternativesRequest,
    FinancialDataUnavailableError,
    ProjectionSummary,
)
from app.service.cashflow.cashflow_service import CashFlowResult, HypotheticalExpense

D = Decimal
TODAY = date(2026, 11, 20)
HORIZON_END = TODAY + timedelta(days=29)  # 19 December
SETUP_MISSING = "Inserisci il saldo iniziale per calcolare la proiezione."


def projection(minimum: str, sts: str, risk: str, first_balance: str = "1450.00"):
    balances = [
        DailyBalanceRead(date=TODAY + timedelta(days=i), balance=D("1000.00")) for i in range(30)
    ]
    balances[0] = DailyBalanceRead(date=TODAY, balance=D(first_balance))
    return ProjectionRead(
        daily_balances=balances,
        minimum_balance=D(minimum),
        critical_date=date(2026, 11, 30),
        safe_to_spend=D(sts),
        daily_safe_to_spend=D("12.97"),
        risk_level=risk,
    )


def rule(id_rule: int, type: str, amount: str, first: date, processed: date | None = None):
    return RecurringRule(
        id_recurring_rule=id_rule,
        type=type,
        amount=D(amount),
        frequency="monthly",
        first_occurrence_date=first,
        end_date=None,
        last_processed_occurrence_date=processed,
        status="active",
    )


SALARY = rule(1, "income", "1500.00", date(2026, 10, 27))
RENT = rule(2, "expense", "600.00", date(2026, 10, 5))  # 5 December
GOAL = rule(3, "saving", "100.00", date(2026, 10, 25))  # 25 November
# Today's gym fee is already a transaction (Scheduler): the engine does not count it again.
GYM = rule(4, "expense", "50.00", date(2026, 10, 20), processed=TODAY)
DENTIST = PlannedMovement(1, "Dentista", "expense", D("150.00"), date(2026, 12, 2))
REFUND = PlannedMovement(2, "Rimborso", "income", D("80.00"), date(2026, 12, 3))


class FakeReader:
    def __init__(self, income_rules, safety_buffer="300.00"):
        self.income_rules = list(income_rules)
        self.safety_buffer = D(safety_buffer)

    async def get_income_rules(self, id_user, as_of):
        return self.income_rules

    async def get_projection_settings(self, id_user):
        return SimpleNamespace(safety_buffer=self.safety_buffer, horizon_days=30)


class FakeCashFlowDAO:
    """`projection_reader()` yields the same reader and counts how many reads were opened."""

    def __init__(self, reader):
        self.reader = reader
        self.reads = 0

    @asynccontextmanager
    async def projection_reader(self):
        self.reads += 1
        yield self.reader


class FakeCashFlow:
    def __init__(self, result=None, error=None):
        self.result, self.error = result, error
        self.calls = []

    async def calculate_cash_flow_result(self, id_user, as_of, *, reader=None):
        self.calls.append((id_user, as_of, reader))
        if self.error is not None:
            raise ConflictError(self.error)
        return self.result


class FakeSimulator:
    """Returns `before` without a scenario and `after` with it, or raises `error`."""

    def __init__(self, before=None, after=None, error=None):
        self.before, self.after, self.error = before, after, error
        self.calls = []
        self.discarded = []

    async def evaluate_scenario(self, id_user, today, scenario, reader):
        self.calls.append((id_user, today, scenario, reader))
        if self.error is not None:
            raise self.error
        return self.before if scenario is None else self.after

    def discard_scenario(self, scenario):
        self.discarded.append(scenario)


def adapter(reader, cashflow=None, simulator=None):
    dao = FakeCashFlowDAO(reader)
    return dao, EngineFinancialData(dao, cashflow or FakeCashFlow(), simulator or FakeSimulator())


# --- situation ---------------------------------------------------------------------------------


async def test_tf01_situation_reads_every_value_from_the_engine():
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
    assert cashflow.calls == [(7, TODAY, reader)]  # same consistent read as the income rules
    assert situation.as_of == TODAY
    assert situation.balance_today == D("1450.00")  # end of today, first day of the projection
    assert situation.projection == ProjectionSummary(
        D("780.00"), date(2026, 11, 30), D("480.00"), "Sostenibile"
    )
    assert situation.daily_safe_to_spend == D("12.97")
    assert situation.safety_buffer == D("300.00")
    assert situation.horizon_end_date == HORIZON_END
    assert situation.next_income_date == date(2026, 11, 27)
    # Dentist 150 + rent 600 (5 Dec) + goal 100 (25 Nov) + gym 50 (20 Dec, beyond the horizon:
    # 0; today's one already registered): 850. Salary and refund are incomes.
    assert situation.upcoming_outflows_total == D("850.00")


async def test_tf02_situation_without_income_rules_has_no_next_income():
    result = CashFlowResult(projection("780.00", "480.00", "Sostenibile"), D("300.00"), [], [])
    _, data = adapter(FakeReader([]), FakeCashFlow(result))

    situation = await data.situation(7, TODAY)

    assert situation.next_income_date is None
    assert situation.upcoming_outflows_total == D("0.00")


async def test_tf03_situation_without_projection_raises_the_engine_error():
    _, data = adapter(FakeReader([]), FakeCashFlow(error=SETUP_MISSING))

    with pytest.raises(ConflictError, match="saldo iniziale"):
        await data.situation(7, TODAY)


# --- simulate_expense --------------------------------------------------------------------------


async def test_tf04_simulation_compares_the_projection_without_and_with_the_expense():
    """SC_RF_PRE_5: 600 € today; Saldo Minimo 180 € under the 300 € Safety Buffer."""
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
    assert simulation.amount == D("600.00")
    assert simulation.expense_date == TODAY
    assert simulation.before.minimum_balance == D("780.00")
    assert simulation.after == ProjectionSummary(
        D("180.00"), date(2026, 11, 30), D("0.00"), "Attenzione"
    )
    assert simulation.safety_buffer == D("300.00")
    assert simulation.buffer_shortfall == D("120.00")
    assert simulation.next_income_date == date(2026, 11, 27)


async def test_tf05_simulation_rejected_by_the_engine_raises_its_error():
    error = ValueError("La data della spesa ipotetica deve rientrare nell'orizzonte.")
    _, data = adapter(FakeReader([]), simulator=FakeSimulator(error=error))

    with pytest.raises(ValueError, match="orizzonte"):
        await data.simulate_expense(7, TODAY, D("600.00"), date(2027, 6, 1))


async def test_tf06_simulation_without_setup_raises_the_engine_error():
    _, data = adapter(FakeReader([]), simulator=FakeSimulator(error=ConflictError(SETUP_MISSING)))

    with pytest.raises(ConflictError):
        await data.simulate_expense(7, TODAY, D("600.00"), TODAY)


# --- compare_alternatives ----------------------------------------------------------------------


async def test_tf07_alternatives_unavailable_without_the_simulator():
    dao, data = adapter(FakeReader([]))

    with pytest.raises(FinancialDataUnavailableError):
        await data.compare_alternatives(7, TODAY, AlternativesRequest(D("600.00")))
    assert dao.reads == 0


class StubAlternativeSimulator:
    """AlternativeSimulator of SS6: records the request and returns the prepared options."""

    def __init__(self, options=(), error=None):
        self.options, self.error = list(options), error
        self.calls = []

    async def compare_alternatives(self, id_user, data, today, *, check_category=True):
        self.calls.append((id_user, data, today, check_category))
        if self.error:
            raise self.error
        return SimpleNamespace(options=self.options)


def option(mode, payment_date, minimum, total, **extra):
    """Option like PaymentOptionRead: only the fields read by EngineFinancialData."""
    summary = SimpleNamespace(
        minimum_balance=D(minimum),
        critical_date=date(2026, 11, 30),
        safe_to_spend=D("0.00"),
        risk_level="Attenzione",
    )
    values = {"installments": None, "installment_amount": None, "taeg": None}
    return SimpleNamespace(
        mode=mode,
        payment_date=payment_date,
        projection=summary,
        total_cost=D(total),
        active_installments_in_month=D("0.00"),
        **(values | extra),
    )


def with_simulator(simulator) -> EngineFinancialData:
    return EngineFinancialData(None, None, None, alternatives=simulator)


async def test_tf08_alternatives_postponed_to_the_next_income():
    simulator = StubAlternativeSimulator(
        [
            option("immediate", TODAY, "180.00", "600.00"),
            option("postponed", date(2026, 11, 27), "540.00", "600.00"),
        ]
    )
    result = await with_simulator(simulator).compare_alternatives(
        7, TODAY, AlternativesRequest(D("600.00"))
    )

    ((_, data, _, check_category),) = simulator.calls
    assert check_category is False
    assert data.expense_date == TODAY and data.postpone_to_next_income is True
    assert [o.mode for o in result.outcomes] == ["immediate", "postponed"]
    assert result.highest_minimum_mode == "postponed"


async def test_tf09_alternatives_with_a_date_and_instalments():
    simulator = StubAlternativeSimulator(
        [
            option("immediate", TODAY, "180.00", "600.00"),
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
    request = AlternativesRequest(D("600.00"), date(2026, 12, 5), 12, D("5.90"))
    result = await with_simulator(simulator).compare_alternatives(7, TODAY, request)

    data = simulator.calls[0][1]
    assert (data.postponed_date, data.installments, data.taeg) == (
        date(2026, 12, 5),
        12,
        D("5.90"),
    )
    assert result.outcomes[1].monthly_installment == D("51.66")


async def test_tf10_alternatives_engine_error_reaches_the_tools():
    error = ConflictError("Inserisci il saldo iniziale per avviare la simulazione")

    with pytest.raises(ConflictError) as exc:
        await with_simulator(StubAlternativeSimulator(error=error)).compare_alternatives(
            7, TODAY, AlternativesRequest(D("600.00"))
        )
    assert exc.value is error
