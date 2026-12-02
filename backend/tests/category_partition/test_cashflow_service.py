from contextlib import nullcontext
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import create_autospec

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.dao.cashflow.cashflow_dao import CashFlowDAO, PlannedMovement, ProjectionSettings
from app.models.recurring_rule.recurring_rule_model import RecurringRuleModel
from app.service.cashflow.cashflow_service import CashFlowService
from app.service.cashflow.forecast_engine import ForecastEngine

START = date(2026, 11, 1)


@dataclass(frozen=True)
class Scenario:
    start: date = START
    horizon: int = 30
    opening: int = 300
    monthly: int | None = None
    supplied: tuple[int, ...] | None = (0,) * 30
    engine_daily: int | None = None
    planned: tuple = ()
    recurring: tuple = ()
    repeat: bool = False
    read_error: bool = False


@dataclass(frozen=True)
class Expected:
    balances: list
    critical: date
    sts: str
    daily_sts: str
    risk: str = "Sostenibile"
    missing_estimate: bool = False


def movement(identifier, kind, amount, day):
    return PlannedMovement(identifier, kind, kind, Decimal(amount), day)


def recurring(kind, amount, first, end=None, processed=None):
    return RecurringRuleModel(
        type=kind,
        amount=Decimal(amount),
        frequency="monthly",
        first_occurrence_date=first,
        end_date=end,
        last_processed_occurrence_date=processed,
        status="active",
    )


def horizon_case(days, daily_sts, identifier):
    last = START + timedelta(days=days - 1)
    return pytest.param(
        Scenario(horizon=days, supplied=(0,) * days, planned=(movement(1, "expense", 49, last),)),
        Expected([300] * (days - 1) + [251], last, "201", daily_sts),
        id=identifier,
    )


NOV_2 = date(2026, 11, 2)
NOV_30 = date(2026, 11, 30)
PROJECTIONS = [
    pytest.param(
        Scenario(monthly=60, supplied=(3,) + (1,) * 29),
        Expected(list(range(297, 267, -1)), NOV_30, "218", "7.27"),
        id="TC_1.3.1",
    ),
    pytest.param(
        Scenario(monthly=60, supplied=None, engine_daily=3),
        Expected([300 - 3 * k for k in range(1, 31)], NOV_30, "160", "5.33"),
        id="TC_1.3.2",
    ),
    pytest.param(
        Scenario(monthly=60, supplied=None, engine_daily=0),
        Expected([300] * 30, START, "250", "8.33"),
        id="TC_1.3.3",
    ),
    pytest.param(
        Scenario(monthly=60, supplied=None),
        Expected([300 - 2 * k for k in range(1, 31)], NOV_30, "190", "6.33"),
        id="TC_1.3.4",
    ),
    pytest.param(
        Scenario(supplied=None),
        Expected([300] * 30, START, "250", "8.33", missing_estimate=True),
        id="TC_1.3.5",
    ),
    pytest.param(
        Scenario(planned=(movement(1, "expense", 25, START),)),
        Expected([275] * 30, START, "225", "7.50"),
        id="TC_1.3.6",
    ),
    pytest.param(
        Scenario(
            planned=(movement(1, "income", 30, NOV_2), movement(2, "expense", 15, NOV_2)),
            recurring=(
                recurring("expense", 8, NOV_2, NOV_2),
                recurring("saving", 10, NOV_2, NOV_2),
            ),
        ),
        Expected([300] + [297] * 29, NOV_2, "247", "8.23"),
        id="TC_1.3.7",
    ),
    pytest.param(
        Scenario(
            start=date(2026, 11, 12),
            opening=310,
            supplied=None,
            engine_daily=8,
            repeat=True,
            recurring=(recurring("income", 650, START, processed=START),),
        ),
        Expected(
            [310 - 8 * k for k in range(1, 20)] + [960 - 8 * k for k in range(20, 31)],
            NOV_30,
            "108",
            "5.68",
        ),
        id="TC_1.3.8",
    ),
    pytest.param(
        Scenario(planned=(movement(1, "expense", 260, date(2026, 11, 3)),)),
        Expected([300, 300] + [40] * 28, date(2026, 11, 3), "0", "0", risk="Attenzione"),
        id="TC_1.3.9",
    ),
    horizon_case(30, "6.70", "TC_1.3.10"),
    horizon_case(60, "3.35", "TC_1.3.11"),
    horizon_case(90, "2.23", "TC_1.3.12"),
    pytest.param(
        Scenario(planned=(movement(1, "expense", 49, date(2026, 12, 1)),)),
        Expected([300] * 30, START, "250", "8.33"),
        id="TC_1.3.13",
    ),
    pytest.param(
        Scenario(start=NOV_30, monthly=93, supplied=None),
        Expected(
            [Decimal("296.90") - 3 * k for k in range(30)],
            date(2026, 12, 29),
            "159.90",
            "5.33",
        ),
        id="TC_1.3.14",
    ),
    pytest.param(Scenario(read_error=True), None, id="TC_1.3.15"),
]


class TestCashFlowService:
    @pytest.mark.parametrize("scenario, expected", PROJECTIONS)
    async def test_calculate_cash_flow(self, scenario, expected):
        dao = create_autospec(CashFlowDAO, instance=True)
        reader = create_autospec(CashFlowDAO, instance=True)
        dao.projection_reader.side_effect = lambda: nullcontext(reader)
        monthly = None if scenario.monthly is None else Decimal(scenario.monthly)
        reader.get_projection_settings.return_value = ProjectionSettings(
            Decimal(50), scenario.horizon, monthly
        )
        reader.get_starting_balance.return_value = Decimal(scenario.opening)

        def planned_in_range(id_user, start_date, end_date):
            return [m for m in scenario.planned if start_date <= m.planned_date <= end_date]

        reader.get_planned_transactions.side_effect = planned_in_range
        reader.get_recurring_rules.return_value = list(scenario.recurring)
        reader.get_income_rules.return_value = [r for r in scenario.recurring if r.type == "income"]
        engine = create_autospec(ForecastEngine, instance=True)
        service = CashFlowService(dao, engine)
        dates = [scenario.start + timedelta(days=i) for i in range(scenario.horizon)]
        forecast = None
        if scenario.engine_daily is not None:
            forecast = dict.fromkeys(dates, Decimal(scenario.engine_daily))
        engine.forecast_daily_expenses.return_value = forecast
        supplied = None
        if scenario.supplied is not None:
            supplied = dict(zip(dates, map(Decimal, scenario.supplied), strict=True))

        if scenario.read_error:
            reader.get_planned_transactions.side_effect = SQLAlchemyError("lettura fallita")
            with pytest.raises(SQLAlchemyError, match="lettura fallita"):
                await service.calculate_cash_flow(101, scenario.start, forecast_expenses=supplied)
            reader.get_starting_balance.assert_awaited_once_with(101, scenario.start)
            return

        result = await service.calculate_cash_flow(101, scenario.start, forecast_expenses=supplied)
        assert [d.date for d in result.daily_balances] == dates
        assert [d.balance for d in result.daily_balances] == expected.balances
        assert result.minimum_balance == min(expected.balances)
        assert result.critical_date == expected.critical
        assert result.safe_to_spend == Decimal(expected.sts)
        assert result.daily_safe_to_spend == Decimal(expected.daily_sts)
        assert result.risk_level == expected.risk
        assert result.variable_expense_estimate_missing is expected.missing_estimate
        reader.get_projection_settings.assert_awaited_once_with(101)
        reader.get_starting_balance.assert_awaited_once_with(101, scenario.start)
        reader.get_planned_transactions.assert_awaited_once_with(101, scenario.start, dates[-1])
        reader.get_recurring_rules.assert_awaited_once_with(101, scenario.start, dates[-1])
        reader.get_income_rules.assert_awaited_once_with(101, scenario.start)
        if supplied is None:
            engine.forecast_daily_expenses.assert_awaited_once_with(
                reader=reader, id_user=101, as_of=scenario.start, horizon_days=scenario.horizon
            )
        else:
            engine.forecast_daily_expenses.assert_not_awaited()
        if scenario.repeat:
            assert await service.calculate_cash_flow(101, scenario.start) == result

    @pytest.mark.parametrize(
        ("minimum_balance", "safety_buffer", "expected_risk"),
        [
            pytest.param("-0.01", "50.00", "Critico", id="TC_1.4.1"),
            pytest.param("0.00", "0.00", "Sostenibile", id="TC_1.4.2"),
            pytest.param("0.00", "50.00", "Attenzione", id="TC_1.4.3"),
            pytest.param("50.01", "50.00", "Sostenibile", id="TC_1.4.4"),
            pytest.param("50.00", "50.00", "Sostenibile", id="TC_1.4.5"),
            pytest.param("49.99", "50.00", "Attenzione", id="TC_1.4.6"),
        ],
    )
    def test_classify_risk(self, minimum_balance, safety_buffer, expected_risk):
        risk = CashFlowService.classify_risk(Decimal(minimum_balance), Decimal(safety_buffer))

        assert risk == expected_risk
