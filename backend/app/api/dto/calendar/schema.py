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
    """Calendar of a month, limited to the days in the projection horizon (RF_CG_1).

    `horizon_start` (today) and `horizon_end` are the first and last day of the projection
    (30, 60 or 90 days, RF_CF_5): the days of the month outside them have no entry and no
    balance, so a past month or a month beyond the horizon is empty. `days` lists only the days
    with at least one entry. `daily_balances` is the balance expected at the end of every day
    of the month in the horizon, entries or not: the same values of the dashboard, which also
    subtract the estimated variable expenses (RF_PRE_1), not shown as entries. When the
    projection cannot be computed yet it is empty and `forecast_unavailable_reason` says why.
    """

    month: str
    horizon_start: date
    horizon_end: date
    total_income: Decimal
    total_expense: Decimal
    total_saving: Decimal
    days: list[CalendarDay]
    daily_balances: list[DailyBalanceRead] = []
    forecast_unavailable_reason: str | None = None
