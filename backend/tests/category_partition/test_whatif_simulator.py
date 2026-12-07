"""Unit test of WhatIfSimulator designed with Category Partition (TCS, SS6, TC_4.1.1–TC_4.1.9).

Categories, choices and test frames are in the Test Plan (Unit Test Cases → SS6 → WhatIfSimulator).
The DAOs are test stubs (`create_autospec`), as in the Cash Flow Engine tests; the Cash Flow Engine
itself is the real one, so the oracles are the values computed by hand in the TCS.

Reference environment (TCS): user 101, horizon 30 days, Safety Buffer 300 €, balance 600 €
reconciled on 20/11/2026, monthly salary of 1.500 € on the 27th, expense category 7.
today = 20/11/2026, so the horizon ends on 19/12/2026.
"""

from contextlib import nullcontext
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import create_autospec

import pytest
from pydantic import ValidationError

from app.api.dto.simulation.schema import SimulationRequest
from app.core.exceptions import ConflictError, NotFoundError
from app.dao.cashflow.cashflow_dao import CashFlowDAO, ProjectionSettings, ReconciledBalance
from app.dao.simulation.simulation_dao import SimulationDAO
from app.models.recurring_rule.recurring_rule_model import RecurringRule
from app.service.simulation import messages as msg
from app.service.simulation import whatif_simulator as module
from app.service.simulation.whatif_simulator import SimulationInputError, WhatIfSimulator

USER = 101
TODAY = date(2026, 11, 20)
CATEGORY = 7
OTHER_USERS_CATEGORY = 99
SALARY = RecurringRule(
    type="income",
    amount=Decimal("1500"),
    frequency="monthly",
    first_occurrence_date=date(2026, 11, 27),
    end_date=None,
    last_processed_occurrence_date=None,
    status="active",
)


class StubCategories:
    """Test stub of SimulationDAO: category 7 is an expense category of user 101."""

    def __init__(self, _db):
        pass

    async def is_usable_expense_category(self, id_user: int, id_category: int) -> bool:
        return id_user == USER and id_category == CATEGORY


def build(monkeypatch, *, reconciled: bool = True):
    dao = create_autospec(CashFlowDAO, instance=True)
    reader = create_autospec(CashFlowDAO, instance=True)
    reader.db = object()
    dao.projection_reader.side_effect = lambda: nullcontext(reader)
    reader.get_projection_settings.return_value = ProjectionSettings(Decimal("300"), 30, None)
    reader.get_reconciled_balance.return_value = (
        ReconciledBalance(Decimal("600"), TODAY) if reconciled else None
    )
    reader.get_starting_balance.return_value = Decimal("600")
    reader.get_first_reconciliation_date.return_value = TODAY  # < 30 days: no forecast
    reader.get_planned_transactions.return_value = []
    reader.get_recurring_rules.return_value = [SALARY]
    reader.get_income_rules.return_value = [SALARY]
    monkeypatch.setattr(module, "SimulationDAO", StubCategories)
    simulator = WhatIfSimulator(dao, create_autospec(SimulationDAO, instance=True))
    return simulator, reader


def request(amount: str, day: date, category: int = CATEGORY) -> dict:
    return {"amount": Decimal(amount), "expense_date": day, "id_category": category}


# (Test Case ID, input, reconciliation present, expected)
CASES = [
    ("TC_4.1.1", request("180", date(2026, 11, 26)), False, ("conflict", msg.SETUP_REQUIRED)),
    ("TC_4.1.2", request("0", date(2026, 11, 26)), True, ("validation", msg.AMOUNT_NOT_POSITIVE)),
    (
        "TC_4.1.3",
        request("180.123", date(2026, 11, 26)),
        True,
        ("validation", msg.AMOUNT_TWO_DECIMALS),
    ),
    ("TC_4.1.4", request("180", date(2026, 11, 19)), True, ("date", msg.DATE_OUT_OF_HORIZON)),
    ("TC_4.1.5", request("180", date(2026, 12, 20)), True, ("date", msg.DATE_OUT_OF_HORIZON)),
    (
        "TC_4.1.6",
        request("180", date(2026, 11, 26), OTHER_USERS_CATEGORY),
        True,
        ("category", msg.CATEGORY_NOT_FOUND),
    ),
    # outcome: (risk, minimum balance, critical date, residual STS, STS before, alternatives)
    (
        "TC_4.1.7",
        request("180", date(2026, 11, 26)),
        True,
        ("ok", ("Sostenibile", "420", date(2026, 11, 26), "120", "300", False)),
    ),
    (
        "TC_4.1.8",
        request("400", date(2026, 11, 20)),
        True,
        ("ok", ("Attenzione", "200", date(2026, 11, 20), "0", "300", True)),
    ),
    (
        "TC_4.1.9",
        request("2200", date(2026, 12, 19)),
        True,
        ("ok", ("Critico", "-100", date(2026, 12, 19), "0", "300", True)),
    ),
]


class TestWhatIfSimulator:
    @pytest.mark.parametrize(
        ("tc", "data", "reconciled", "expected"), CASES, ids=[c[0] for c in CASES]
    )
    async def test_submit_simulation(self, monkeypatch, tc, data, reconciled, expected):
        simulator, reader = build(monkeypatch, reconciled=reconciled)
        kind, value = expected

        if kind == "validation":  # flow 4.a: rejected before reaching the simulator
            with pytest.raises(ValidationError, match=value):
                SimulationRequest(**data)
            return

        body = SimulationRequest(**data)
        errors = {
            "conflict": ConflictError,
            "date": SimulationInputError,
            "category": NotFoundError,
        }
        if kind in errors:
            with pytest.raises(errors[kind], match=value):
                await simulator.submit_simulation(USER, body, TODAY)
            return

        risk, minimum, critical, residual, before, alternatives = value
        result = await simulator.submit_simulation(USER, body, TODAY)
        assert result.risk_level == risk
        assert result.minimum_balance == Decimal(minimum)
        assert result.critical_date == critical
        assert result.residual_safe_to_spend == Decimal(residual)
        assert result.safe_to_spend_before == Decimal(before)
        assert result.risk_level_before == "Sostenibile"
        assert result.suggest_alternatives is alternatives

        # The two projections cover the same 30 days and differ exactly by the expense
        with_days = result.projection_with_expense.daily_balances
        without_days = result.projection_without_expense.daily_balances
        assert [d.date for d in with_days] == [TODAY + timedelta(days=i) for i in range(30)]
        for w, wo in zip(with_days, without_days, strict=True):
            gap = body.amount if w.date >= body.expense_date else Decimal("0")
            assert wo.balance - w.balance == gap

        # RNF_AF_1: only reads on the data source
        assert all(call[0].startswith("get_") for call in reader.mock_calls if call[0])
