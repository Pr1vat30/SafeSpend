"""Test data and stubs shared by the calendar tests (RF_CG_1).

The stubs replace the SS3 DAOs (rules, planned movements, categories) and the Cash Flow Engine
of SS2, and record how the calendar calls them.
"""

from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

from app.api.dto.cashflow.schema import DailyBalanceRead, ProjectionRead
from app.core.exceptions import ConflictError
from app.models.planned_transaction.planned_transaction_model import PlannedTransactionModel
from app.models.recurring_rule.recurring_rule_model import RecurringRuleModel
from app.service.calendar.calendar_service import CalendarService
from app.service.cashflow.cashflow_service import CashFlowResult

CATEGORIES = [SimpleNamespace(id_category=3, name="Salute e Fitness")]


def rule(**overrides) -> RecurringRuleModel:
    """Recurring rule of the scenario SC_RF_GES_10 (gym, 50 € on day 10), with `overrides`."""
    values = {
        "id_recurring_rule": 1,
        "id_user": 1,
        "name": "Palestra",
        "type": "expense",
        "amount": Decimal("50.00"),
        "frequency": "monthly",
        "first_occurrence_date": date(2026, 11, 10),
        "end_date": None,
        "is_installment": False,
        "id_category": 3,
        "status": "active",
    }
    return RecurringRuleModel(**(values | overrides))


def planned(**overrides) -> PlannedTransactionModel:
    """One-off planned expense (dentist, 150 € on 20 December 2026), with `overrides`."""
    values = {
        "id_planned_transaction": 1,
        "id_user": 1,
        "name": "Dentista",
        "type": "expense",
        "amount": Decimal("150.00"),
        "planned_date": date(2026, 12, 20),
        "id_category": 3,
        "status": "planned",
    }
    return PlannedTransactionModel(**(values | overrides))


def balances(first: date, *amounts: str) -> list[DailyBalanceRead]:
    """Consecutive end-of-day balances from `first`."""
    return [
        DailyBalanceRead(date=first + timedelta(days=i), balance=Decimal(amount))
        for i, amount in enumerate(amounts)
    ]


class FakeRuleDAO:
    """Like `RecurringRuleDAO.list_by_user`: the rules with the requested status."""

    def __init__(self, rules):
        self.rules = list(rules)
        self.calls: list[tuple[int, str | None]] = []

    async def list_by_user(self, user_id: int, status: str | None = None):
        self.calls.append((user_id, status))
        return [r for r in self.rules if status is None or r.status == status]


class FakePlannedDAO:
    """Like `PlannedTransactionDAO.list_by_user`: the movements between the requested dates."""

    def __init__(self, planned):
        self.planned = list(planned)
        self.calls: list[tuple[int, date | None, date | None]] = []

    async def list_by_user(self, user_id, status=None, type=None, date_from=None, date_to=None):
        self.calls.append((user_id, date_from, date_to))
        return [
            p
            for p in self.planned
            if (date_from is None or p.planned_date >= date_from)
            and (date_to is None or p.planned_date <= date_to)
        ]


class FakeCategoryDAO:
    def __init__(self, categories):
        self.categories = list(categories)
        self.calls: list[int] = []

    async def list_visible(self, user_id: int):
        self.calls.append(user_id)
        return self.categories


class FakeProfileDAO:
    """Like `FinancialProfileDAO.get`: a profile with `horizon_days`, or None (no profile)."""

    def __init__(self, horizon_days: int | None):
        self.horizon_days = horizon_days
        self.calls: list[int] = []

    async def get(self, id_user: int):
        self.calls.append(id_user)
        if self.horizon_days is None:
            return None
        return SimpleNamespace(id_user=id_user, horizon_days=self.horizon_days)


class FakeCashFlow:
    """Returns a projection with the given daily balances, or fails with `error` (409)."""

    def __init__(self, daily_balances=(), error: str | None = None):
        self.daily_balances = list(daily_balances)
        self.error = error
        self.calls: list[tuple[int, date]] = []

    async def calculate_cash_flow_result(self, id_user: int, as_of: date) -> CashFlowResult:
        self.calls.append((id_user, as_of))
        if self.error is not None:
            raise ConflictError(self.error)
        minimum = min(
            self.daily_balances,
            key=lambda b: (b.balance, b.date),
            default=DailyBalanceRead(date=as_of, balance=Decimal("0.00")),
        )
        projection = ProjectionRead(
            daily_balances=self.daily_balances,
            minimum_balance=minimum.balance,
            critical_date=minimum.date,
            safe_to_spend=Decimal("0.00"),
            daily_safe_to_spend=Decimal("0.00"),
            risk_level="Sostenibile",
        )
        return CashFlowResult(projection, Decimal("0.00"), [], [])


class Stubs:
    """The stubs of a calendar, and the service built on them. The default horizon of 60 days
    from 30 November 2026 covers the whole of December."""

    def __init__(
        self,
        rules=(),
        planned=(),
        categories=CATEGORIES,
        horizon_days: int | None = 60,
        daily_balances=(),
        error=None,
    ):
        self.rules = FakeRuleDAO(rules)
        self.planned = FakePlannedDAO(planned)
        self.categories = FakeCategoryDAO(categories)
        self.profiles = FakeProfileDAO(horizon_days)
        self.cash_flow = FakeCashFlow(daily_balances, error)
        self.service = CalendarService(
            self.rules, self.planned, self.categories, self.profiles, self.cash_flow
        )

    @property
    def read_anything(self) -> bool:
        return bool(self.profiles.calls or self.read_movements)

    @property
    def read_movements(self) -> bool:
        """Whether the calendar read rules, planned movements, categories or the projection."""
        return bool(
            self.rules.calls or self.planned.calls or self.categories.calls or self.cash_flow.calls
        )
