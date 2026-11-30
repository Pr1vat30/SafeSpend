"""Income/expense calendar (RF_CG_1).

The calendar shows the recurring rules (incomes, expenses and goal allocations) and the planned
movements of a month and, for the days of the month inside the projection horizon, the balance
expected at the end of the day.

The calendar owns no table (SDD §5.2): it reads the rules, the planned movements and the
categories through the DAOs of SS3, and takes the expected balance from the Cash Flow Engine of
SS2, so the calendar and the dashboard always show the same projection. Occurrences of the
recurring rules are computed on request with the same `expand_occurrences` of the engine, so
nothing is written to the database.
"""

from calendar import monthrange
from collections import defaultdict
from datetime import date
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
# Every planned movement of the month except the cancelled ones: like the occurrences of the
# recurring rules, `recorded` movements stay on their day (the calendar does not read the
# transactions, so nothing is shown twice).
HIDDEN_PLANNED_STATUS = "cancelled"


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
        cash_flow: CashFlow,
    ):
        self.rules = rules
        self.planned = planned
        self.categories = categories
        self.cash_flow = cash_flow

    async def get_month(self, user_id: int, year: int, month: int, as_of: date) -> CalendarMonth:
        """Recurring and planned movements of the user in a month, grouped by day, with the
        expected end-of-day balance of the days from `as_of` (today) to the end of the horizon."""
        start = date(year, month, 1)
        stop = date(year, month, monthrange(year, month)[1])
        categories = {c.id_category: c.name for c in await self.categories.list_visible(user_id)}

        by_day: dict[date, list[CalendarEntry]] = defaultdict(list)
        for rule in await self.rules.list_by_user(user_id, status="active"):
            for day in expand_occurrences(
                rule.first_occurrence_date, rule.frequency, start, stop, rule.end_date
            ):
                by_day[day].append(_rule_entry(rule, categories))
        for planned in await self.planned.list_by_user(user_id, date_from=start, date_to=stop):
            if planned.status != HIDDEN_PLANNED_STATUS:
                by_day[planned.planned_date].append(_planned_entry(planned, categories))

        days = [_day(day, by_day[day]) for day in sorted(by_day)]
        balances, unavailable = await self._expected_balances(user_id, start, stop, as_of)
        return CalendarMonth(
            month=f"{year:04d}-{month:02d}",
            total_income=sum((d.total_income for d in days), ZERO),
            total_expense=sum((d.total_expense for d in days), ZERO),
            total_saving=sum((d.total_saving for d in days), ZERO),
            days=days,
            daily_balances=balances,
            forecast_unavailable_reason=unavailable,
        )

    async def _expected_balances(
        self, user_id: int, start: date, stop: date, as_of: date
    ) -> tuple[list[DailyBalanceRead], str | None]:
        """End-of-day balances of the projection (RF_CF_1) that fall in the month.

        A past month has no projection. When the projection cannot be computed yet (no
        financial profile or no starting balance) the calendar still shows the movements, with
        the reason instead of the balances.
        """
        if stop < as_of:
            return [], None
        try:
            result = await self.cash_flow.calculate_cash_flow_result(user_id, as_of)
        except ConflictError as exc:
            return [], exc.message
        balances = result.projection.daily_balances
        return [b for b in balances if start <= b.date <= stop], None
