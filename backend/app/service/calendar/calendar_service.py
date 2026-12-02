"""Income/expense calendar (RF_CG_1).

The calendar shows, for the days of a month that fall in the projection horizon (from today for
30, 60 or 90 days, RF_CF_5), the occurrences of the recurring rules (incomes, expenses and goal
allocations), the planned movements and the balance expected at the end of the day. The days
outside the horizon are empty: the past is in the transactions, not in the calendar.

The calendar owns no table (SDD §5.2): it reads the rules, the planned movements and the
categories through the DAOs of SS3, and takes the expected balance from the Cash Flow Engine of
SS2, so the calendar and the dashboard always show the same projection. Occurrences of the
recurring rules are computed on request with the same `expand_occurrences` of the engine, so
nothing is written to the database.
"""

from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Protocol

from app.api.dto.calendar.schema import CalendarDay, CalendarEntry, CalendarMonth
from app.api.dto.cashflow.schema import DailyBalanceRead
from app.core.exceptions import ConflictError
from app.models.planned_transaction.planned_transaction_model import PlannedTransactionModel
from app.models.recurring_rule.recurring_rule_model import RecurringRuleModel
from app.service.cashflow.cashflow_service import CashFlowResult
from app.service.cashflow.recurrences import expand_occurrences

ZERO = Decimal("0.00")
# Order of the entries of a day: incomes, expenses, then goal allocations.
TYPE_ORDER = {"income": 0, "expense": 1, "saving": 2}
# Every planned movement of the horizon except the cancelled ones: a `pending_confirmation`
# income of today stays on its day, as in the projection.
HIDDEN_PLANNED_STATUS = "cancelled"
# Horizon of the projection when the user has no financial profile yet (RF_CF_5 default).
DEFAULT_HORIZON_DAYS = 30


class RuleReader(Protocol):
    """What the calendar needs from `RecurringRuleDAO` (SS3)."""

    async def list_by_user(
        self, user_id: int, status: str | None = None
    ) -> list[RecurringRuleModel]: ...


class PlannedReader(Protocol):
    """What the calendar needs from `PlannedTransactionDAO` (SS3)."""

    async def list_by_user(
        self,
        user_id: int,
        status: str | None = None,
        type: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[PlannedTransactionModel]: ...


class CategoryReader(Protocol):
    """What the calendar needs from `CategoryDAO` (SS3): default plus custom categories."""

    async def list_visible(self, user_id: int) -> list: ...


class ProfileReader(Protocol):
    """What the calendar needs from `FinancialProfileDAO` (SS1): the projection horizon."""

    async def get(self, id_user: int): ...


class CashFlow(Protocol):
    """What the calendar needs from `CashFlowService` (SS2)."""

    async def calculate_cash_flow_result(self, id_user: int, as_of: date) -> CashFlowResult: ...


def _rule_entry(rule: RecurringRuleModel, categories: dict[int, str]) -> CalendarEntry:
    return CalendarEntry(
        source="recurring",
        source_id=rule.id_recurring_rule,
        name=rule.name,
        type=rule.type,
        amount=rule.amount,
        id_category=rule.id_category,
        category_name=categories.get(rule.id_category),
        frequency=rule.frequency,
        is_installment=rule.is_installment,
    )


def _planned_entry(planned: PlannedTransactionModel, categories: dict[int, str]) -> CalendarEntry:
    return CalendarEntry(
        source="planned",
        source_id=planned.id_planned_transaction,
        name=planned.name,
        type=planned.type,
        amount=planned.amount,
        id_category=planned.id_category,
        category_name=categories.get(planned.id_category),
    )


def _total(entries: list[CalendarEntry], entry_type: str) -> Decimal:
    return sum((e.amount for e in entries if e.type == entry_type), ZERO)


def _day(day: date, entries: list[CalendarEntry]) -> CalendarDay:
    """Entries of a day (incomes, expenses, savings; then by name), with the day totals."""
    entries = sorted(entries, key=lambda e: (TYPE_ORDER[e.type], e.name, e.source, e.source_id))
    return CalendarDay(
        date=day,
        total_income=_total(entries, "income"),
        total_expense=_total(entries, "expense"),
        total_saving=_total(entries, "saving"),
        entries=entries,
    )


class CalendarService:
    def __init__(
        self,
        rules: RuleReader,
        planned: PlannedReader,
        categories: CategoryReader,
        profiles: ProfileReader,
        cash_flow: CashFlow,
    ):
        self.rules = rules
        self.planned = planned
        self.categories = categories
        self.profiles = profiles
        self.cash_flow = cash_flow

    async def get_calendar(self, user_id: int, year: int, month: int, as_of: date) -> CalendarMonth:
        """Movements of the user in the days of a month that fall in the projection horizon
        (from `as_of`, today, for 30, 60 or 90 days), grouped by day, with the expected
        end-of-day balance (RF_CG_1). The other days of the month are empty."""
        horizon_start, horizon_end = await self._horizon(user_id, as_of)
        lower = max(date(year, month, 1), horizon_start)
        upper = min(date(year, month, monthrange(year, month)[1]), horizon_end)

        days: list[CalendarDay] = []
        balances: list[DailyBalanceRead] = []
        unavailable = None
        if lower <= upper:  # the month overlaps the horizon
            days = await self._days(user_id, lower, upper)
            balances, unavailable = await self._expected_balances(user_id, lower, upper, as_of)

        return CalendarMonth(
            month=f"{year:04d}-{month:02d}",
            horizon_start=horizon_start,
            horizon_end=horizon_end,
            total_income=sum((d.total_income for d in days), ZERO),
            total_expense=sum((d.total_expense for d in days), ZERO),
            total_saving=sum((d.total_saving for d in days), ZERO),
            days=days,
            daily_balances=balances,
            forecast_unavailable_reason=unavailable,
        )

    async def _horizon(self, user_id: int, as_of: date) -> tuple[date, date]:
        """First and last day of the projection: `horizon_days` of the financial profile
        (RF_CF_5), the same the Cash Flow Engine uses; 30 days without a profile."""
        profile = await self.profiles.get(user_id)
        horizon_days = DEFAULT_HORIZON_DAYS if profile is None else profile.horizon_days
        return as_of, as_of + timedelta(days=horizon_days - 1)

    async def _days(self, user_id: int, lower: date, upper: date) -> list[CalendarDay]:
        """Occurrences of the active rules and planned movements between `lower` and `upper`."""
        categories = {c.id_category: c.name for c in await self.categories.list_visible(user_id)}

        by_day: dict[date, list[CalendarEntry]] = defaultdict(list)
        for rule in await self.rules.list_by_user(user_id, status="active"):
            for day in expand_occurrences(
                rule.first_occurrence_date, rule.frequency, lower, upper, rule.end_date
            ):
                by_day[day].append(_rule_entry(rule, categories))
        for planned in await self.planned.list_by_user(user_id, date_from=lower, date_to=upper):
            if planned.status != HIDDEN_PLANNED_STATUS:
                by_day[planned.planned_date].append(_planned_entry(planned, categories))

        return [_day(day, by_day[day]) for day in sorted(by_day)]

    async def _expected_balances(
        self, user_id: int, lower: date, upper: date, as_of: date
    ) -> tuple[list[DailyBalanceRead], str | None]:
        """End-of-day balances of the projection (RF_CF_1) between `lower` and `upper`.

        When the projection cannot be computed yet (no financial profile or no starting
        balance) the calendar still shows the movements, with the reason instead of the
        balances.
        """
        try:
            result = await self.cash_flow.calculate_cash_flow_result(user_id, as_of)
        except ConflictError as exc:
            return [], exc.message
        balances = result.projection.daily_balances
        return [b for b in balances if lower <= b.date <= upper], None
