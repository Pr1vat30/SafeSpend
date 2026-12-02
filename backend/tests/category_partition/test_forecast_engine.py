from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import create_autospec

import pytest

from app.dao.cashflow.cashflow_dao import CashFlowDAO
from app.service.cashflow.forecast_engine import ForecastEngine
from app.service.cashflow.forecast_strategy import Percentile75Strategy

AS_OF = date(2026, 11, 1)
USER_ID = 101
WINDOW_START = date(2026, 8, 3)
OLD_DAY = date(2026, 8, 2)
OCT_2 = date(2026, 10, 2)


def daily_totals(first_day, count, amount, category=1):
    return {(first_day + timedelta(days=i), category): Decimal(amount) for i in range(count)}


# Categoria A: una spesa fuori finestra e 23 giorni da 8 € a fine ottobre.
sparse_history = daily_totals(OLD_DAY, 1, 8) | daily_totals(date(2026, 10, 9), 23, 8)

CASES = [
    pytest.param(None, {}, 30, None, False, id="TC_1.2.1"),
    pytest.param(
        date(2026, 10, 3),
        daily_totals(date(2026, 10, 3), 29, 8),
        30,
        None,
        False,
        id="TC_1.2.2",
    ),
    pytest.param(OCT_2, {}, 30, 0, False, id="TC_1.2.3"),
    pytest.param(
        WINDOW_START,
        daily_totals(WINDOW_START, 90, 4) | daily_totals(AS_OF, 1, 120),
        30,
        4,
        False,
        id="TC_1.2.4",
    ),
    pytest.param(
        OCT_2,
        daily_totals(OCT_2, 8, 8) | daily_totals(date(2026, 10, 10), 8, 8, category=2),
        30,
        12,
        True,
        id="TC_1.2.5",
    ),
    pytest.param(OLD_DAY, daily_totals(OLD_DAY, 1, 80), 30, 0, False, id="TC_1.2.6"),
    pytest.param(OLD_DAY, sparse_history, 30, 6, False, id="TC_1.2.7"),
    pytest.param(
        OLD_DAY,
        sparse_history | daily_totals(WINDOW_START, 90, 2, category=2),
        30,
        8,
        False,
        id="TC_1.2.8",
    ),
    pytest.param(OCT_2, daily_totals(OCT_2, 30, 3), 60, 3, False, id="TC_1.2.9"),
    pytest.param(OCT_2, daily_totals(OCT_2, 30, 5), 90, 5, False, id="TC_1.2.10"),
]


class TestForecastEngine:
    @pytest.mark.parametrize("first, history, horizon, expected, use_reader", CASES)
    async def test_forecast_daily_expenses(self, first, history, horizon, expected, use_reader):
        dao = create_autospec(CashFlowDAO, instance=True)
        engine = ForecastEngine(dao, Percentile75Strategy())
        source = dao
        if use_reader:
            dao.get_first_reconciliation_date.return_value = OCT_2
            dao.get_daily_variable_expenses.return_value = daily_totals(OCT_2, 30, 1)
            source = create_autospec(CashFlowDAO, instance=True)

        def totals_in_window(id_user, start_date, as_of):
            assert id_user == USER_ID
            return {key: value for key, value in history.items() if start_date <= key[0] < as_of}

        source.get_first_reconciliation_date.return_value = first
        source.get_daily_variable_expenses.side_effect = totals_in_window
        kwargs = {"reader": source} if use_reader else {}
        actual = await engine.forecast_daily_expenses(USER_ID, AS_OF, horizon, **kwargs)

        source.get_first_reconciliation_date.assert_awaited_once_with(USER_ID, AS_OF)
        if use_reader:
            dao.get_first_reconciliation_date.assert_not_awaited()
            dao.get_daily_variable_expenses.assert_not_awaited()

        if expected is None:
            assert actual is None
            return

        source.get_daily_variable_expenses.assert_awaited_once_with(
            USER_ID, max(first, WINDOW_START), AS_OF
        )
        expected_days = {AS_OF + timedelta(days=i): Decimal(expected) for i in range(horizon)}
        assert actual == expected_days
