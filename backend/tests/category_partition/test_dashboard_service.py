from contextlib import nullcontext
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import create_autospec, sentinel

import pytest

from app.api.dto.cashflow.schema import DailyBalanceRead, ProjectionRead
from app.core.exceptions import ConflictError
from app.dao.cashflow.cashflow_dao import CashFlowDAO, PlannedMovement, ReconciledBalance
from app.dao.dashboard.dashboard_dao import DashboardDAO
from app.models.recurring_rule.recurring_rule_model import RecurringRuleModel
from app.service.cashflow.cashflow_service import CashFlowResult, CashFlowService
from app.service.dashboard.dashboard_service import DashboardService

AS_OF = date(2026, 12, 1)


def day(number):
    """1 = 1 dicembre; 0 = 30 novembre."""
    return AS_OF + timedelta(days=number - 1)


def projection(segments, sts, daily_sts):
    """Espande i tratti di saldo costante forniti dal TCS (ultimo giorno incluso, saldo)."""
    balances = []
    for last_day, amount in segments:
        for index in range(len(balances) + 1, last_day + 1):
            balances.append(DailyBalanceRead(date=day(index), balance=Decimal(amount)))
    minimum = min(balances, key=lambda row: row.balance)
    return ProjectionRead(
        daily_balances=balances,
        minimum_balance=minimum.balance,
        critical_date=minimum.date,
        safe_to_spend=Decimal(sts),
        daily_safe_to_spend=Decimal(daily_sts),
        risk_level="Sostenibile",
        variable_expense_estimate_missing=False,
    )


@dataclass(frozen=True)
class Case:
    segments: tuple
    sts: int
    daily_sts: str
    expenses: tuple = ()
    income_day: int | None = None
    expected_expenses: tuple = ()
    expected_share: int = 0
    mixed_rules: bool = False


FIVE = (("Pane", 5), ("Bus", 1), ("Libro", 8), ("Pranzo", 3), ("Taxi", 7))
FIVE_ORDERED = (("Bus", 1), ("Pranzo", 3), ("Pane", 5), ("Taxi", 7), ("Libro", 8))
SIX = (("Pane", 9), ("Bus", 2), ("Libro", 12), ("Pranzo", 3), ("Taxi", 7), ("Latte", 5))
FIRST_FIVE = (("Bus", 2), ("Pranzo", 3), ("Latte", 5), ("Taxi", 7), ("Pane", 9))
TWO = (("Libro", 30), ("Bus", 1))
TWO_ORDERED = (("Bus", 1), ("Libro", 30))

CASES = [
    pytest.param("missing_balance", id="TC_2.1.1"),
    pytest.param(Case(((30, 480),), 420, "14.00"), id="TC_2.1.2"),
    pytest.param(Case(((29, 480), (30, 580)), 420, "14.00", income_day=30), id="TC_2.1.3"),
    pytest.param(Case(((30, 580),), 520, "17.33", income_day=1, expected_share=100), id="TC_2.1.4"),
    pytest.param(
        Case(
            ((29, 470), (30, 460)),
            400,
            "13.33",
            expenses=TWO + (("Caffè", 0), ("Cena", 31)),
            expected_expenses=TWO_ORDERED,
        ),
        id="TC_2.1.5",
    ),
    pytest.param(
        Case(
            ((28, 470), (29, 460), (30, 560)),
            400,
            "13.33",
            expenses=(("Libro", 29), ("Bus", 1)),
            income_day=30,
            expected_expenses=(("Bus", 1), ("Libro", 29)),
        ),
        id="TC_2.1.6",
    ),
    pytest.param(
        Case(
            ((29, 570), (30, 560)),
            500,
            "16.67",
            expenses=TWO,
            income_day=1,
            expected_expenses=TWO_ORDERED,
            expected_share=100,
        ),
        id="TC_2.1.7",
    ),
    pytest.param(
        Case(
            ((2, 470), (4, 460), (6, 450), (7, 440), (30, 430)),
            370,
            "12.33",
            expenses=FIVE,
            expected_expenses=FIVE_ORDERED,
        ),
        id="TC_2.1.8",
    ),
    pytest.param(
        Case(
            ((2, 470), (4, 460), (6, 450), (7, 440), (29, 430), (30, 530)),
            370,
            "12.33",
            expenses=FIVE,
            income_day=30,
            expected_expenses=FIVE_ORDERED,
        ),
        id="TC_2.1.9",
    ),
    pytest.param(
        Case(
            ((2, 570), (4, 560), (6, 550), (7, 540), (30, 530)),
            470,
            "15.67",
            expenses=FIVE,
            income_day=1,
            expected_expenses=FIVE_ORDERED,
            expected_share=100,
        ),
        id="TC_2.1.10",
    ),
    pytest.param(
        Case(
            ((1, 480), (3, 470), (5, 460), (6, 450), (7, 440), (11, 430), (30, 420)),
            360,
            "12.00",
            expenses=(("Libro", 12), ("Taxi", 7), ("Bus", 2), ("Pane", 6)),
            expected_expenses=(("Bus", 2), ("Fondo", 4), ("Pane", 6), ("Taxi", 7), ("Palestra", 8)),
            mixed_rules=True,
        ),
        id="TC_2.1.11",
    ),
    pytest.param(
        Case(
            ((1, 480), (2, 470), (4, 460), (6, 450), (8, 440), (11, 430), (29, 420), (30, 520)),
            360,
            "12.00",
            expenses=SIX,
            income_day=30,
            expected_expenses=FIRST_FIVE,
        ),
        id="TC_2.1.12",
    ),
    pytest.param(
        Case(
            ((1, 580), (2, 570), (4, 560), (6, 550), (8, 540), (11, 530), (30, 520)),
            460,
            "15.33",
            expenses=SIX,
            income_day=1,
            expected_expenses=FIRST_FIVE,
            expected_share=100,
        ),
        id="TC_2.1.13",
    ),
    pytest.param("two_users", id="TC_2.1.14"),
]


def alert(identifier, kind, message, trigger, status):
    return dict(
        id_alert=identifier, type=kind, message=message, trigger_date=trigger, status=status
    )


class TestDashboardService:
    @pytest.mark.parametrize("case", CASES)
    async def test_get_dashboard(self, case):
        dao = create_autospec(CashFlowDAO, instance=True)
        reader = create_autospec(CashFlowDAO, instance=True)
        reader.db = sentinel.session
        dao.projection_reader.side_effect = lambda: nullcontext(reader)
        alerts = create_autospec(DashboardDAO, instance=True)
        service = DashboardService(dao, alerts)
        cashflow = create_autospec(CashFlowService, instance=True)
        service.cashflow_service = cashflow

        if case == "missing_balance":
            reader.get_reconciled_balance.return_value = None
            with pytest.raises(ConflictError) as error:
                await service.get_dashboard(101, AS_OF)
            assert str(error.value) == "Inserisci il saldo iniziale per visualizzare la dashboard."
            reader.get_reconciled_balance.assert_awaited_once_with(101, AS_OF)
            cashflow.calculate_cash_flow_result.assert_not_awaited()
            return

        if case == "two_users":
            accounts = [
                (
                    101,
                    120,
                    day(0),
                    90,
                    "3",
                    [
                        alert(12, "impending_expense", "Bolletta", day(1), "active"),
                        alert(11, "sts_drop", "Calo STS", day(0), "read"),
                    ],
                ),
                (
                    202,
                    240,
                    day(-1),
                    210,
                    "7",
                    [alert(21, "risk_level", "Rischio", day(-1), "active")],
                ),
            ]
            for user, amount, reconciled, sts, daily, rows in accounts:
                expected = projection(((30, amount),), sts, daily)
                reader.get_reconciled_balance.return_value = ReconciledBalance(
                    Decimal(amount), reconciled
                )
                cashflow.calculate_cash_flow_result.return_value = CashFlowResult(
                    expected, Decimal(30), [], []
                )
                alerts.get_visible_alerts.return_value = rows
                actual = await service.get_dashboard(user, AS_OF)
                reader.get_reconciled_balance.assert_awaited_with(user, AS_OF)
                cashflow.calculate_cash_flow_result.assert_awaited_with(user, AS_OF, reader=reader)
                alerts.get_visible_alerts.assert_awaited_with(user, session=reader.db)
                assert actual.reconciled_balance == amount
                assert actual.reconciliation_date == reconciled
                assert actual.projection == expected
                assert actual.safety_buffer == 30
                assert actual.sts_from_planned_income == 0
                assert actual.upcoming_expenses == []
                assert [item.model_dump() for item in actual.alerts] == rows
            return

        expected = projection(case.segments, case.sts, case.daily_sts)
        planned = [
            PlannedMovement(i, name, "expense", Decimal(10), day(number))
            for i, (name, number) in enumerate(case.expenses, 1)
        ]
        if case.income_day is not None:
            planned.append(
                PlannedMovement(100, "Rimborso", "income", Decimal(100), day(case.income_day))
            )
        rules = []
        if case.mixed_rules:
            rules = [
                RecurringRuleModel(
                    id_recurring_rule=201,
                    name="Palestra",
                    type="expense",
                    amount=Decimal(10),
                    frequency="weekly",
                    first_occurrence_date=day(1),
                    last_processed_occurrence_date=day(1),
                    end_date=day(8),
                    status="active",
                ),
                RecurringRuleModel(
                    id_recurring_rule=202,
                    name="Fondo",
                    type="saving",
                    amount=Decimal(10),
                    frequency="monthly",
                    first_occurrence_date=day(4),
                    end_date=day(4),
                    status="active",
                ),
            ]
        reader.get_reconciled_balance.return_value = ReconciledBalance(Decimal(600), day(0))
        cashflow.calculate_cash_flow_result.return_value = CashFlowResult(
            expected, Decimal(60), planned, rules
        )
        alerts.get_visible_alerts.return_value = []

        actual = await service.get_dashboard(101, AS_OF)
        assert actual.reconciled_balance == 600
        assert actual.reconciliation_date == day(0)
        assert actual.safety_buffer == 60
        assert actual.projection == expected
        assert actual.sts_from_planned_income == case.expected_share
        assert actual.alerts == []
        assert [(item.name, item.date) for item in actual.upcoming_expenses] == [
            (name, day(number)) for name, number in case.expected_expenses
        ]
        reader.get_reconciled_balance.assert_awaited_once_with(101, AS_OF)
        cashflow.calculate_cash_flow_result.assert_awaited_once_with(101, AS_OF, reader=reader)
        alerts.get_visible_alerts.assert_awaited_once_with(101, session=reader.db)
