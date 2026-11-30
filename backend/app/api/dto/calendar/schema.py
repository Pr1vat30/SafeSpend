"""DTOs of the income/expense calendar (RF_CG_1)."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.api.dto.cashflow.schema import DailyBalanceRead


class CalendarEntry(BaseModel):
    """One income, expense or goal allocation (`saving`) on a day of the calendar.

    `source_id` is the id of the recurring rule (`source="recurring"`) or of the planned movement
    (`source="planned"`). `frequency` is set only for recurring rules.
    """

    source: Literal["recurring", "planned"]
    source_id: int
    name: str
    type: Literal["income", "expense", "saving"]
    amount: Decimal
    id_category: int
    category_name: str | None = None
    frequency: Literal["weekly", "monthly", "yearly"] | None = None
    is_installment: bool = False


class CalendarDay(BaseModel):
    date: date
    total_income: Decimal
    total_expense: Decimal
    total_saving: Decimal
    entries: list[CalendarEntry]


class CalendarMonth(BaseModel):
    """Calendar of a month. `days` lists only the days with at least one entry.

    `daily_balances` is the balance expected at the end of each day of the month that falls in
    the projection (from today to the end of the horizon, RF_CF_1), entries or not: the same
    values of the dashboard. It is empty for a past month or a month beyond the horizon, and
    when the projection cannot be computed yet: then `forecast_unavailable_reason` says why.
    The balances also subtract the estimated variable expenses (RF_PRE_1), which are not
    entries of the calendar.
    """

    month: str
    total_income: Decimal
    total_expense: Decimal
    total_saving: Decimal
    days: list[CalendarDay]
    daily_balances: list[DailyBalanceRead] = []
    forecast_unavailable_reason: str | None = None
