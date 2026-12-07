"""Tests of the income/expense calendar (RF_CG_1): recurring rules (incomes, expenses and
goal allocations), planned movements and expected end-of-day balance.

Category Partition specification (RNF_OP_1) of `expand_occurrences(first, frequency, start,
stop, end)` (occurrences of a rule in a period; the function is shared with the Cash Flow
Engine, `app/service/cashflow/recurrences.py`, so calendar and projection agree):

Parameters
  frequency       weekly | monthly | yearly | unknown [error]
  first           before the period | on the last day of the period | after the period [single]
  end             none | inside the period | before the period [single]
  day of month    1–28 | 29–31 in a shorter month (falls on its last day) | 29 February (leap)

Test frames
  TF01 monthly, first before, end none, day 1–28 (SC_RF_CF_2)
  TF02 monthly, day 31 in shorter months     TF03 weekly across two months
  TF04 yearly, 29 February, leap/not leap    TF05 yearly outside its month
  TF06 end inside the period                 TF07 first after the period [single]
  TF08 unknown frequency [error]             TF09 end before the period [single]
  TF10 first on the last day of the period

Category Partition specification of `CalendarService.get_calendar(user_id, year, month, as_of)`:

Environment (stubs of the SS3 DAOs, of the financial profile and of the Cash Flow Engine)
  rules           none | one | several on the same day | weekly (many occurrences)
                  | not active [single]
  planned         none | one | on the same day as rules
                  | status planned, pending_confirmation, recorded | cancelled [single]
  entry type      income | expense | saving
  category        visible | unknown [single]
  horizon         30 | 60 days of the profile | no profile (default 30 days) [single]
  month vs horizon  past [single] | contains today | inside | contains the horizon end
                  | beyond the horizon [single]
  projection      available | profile or starting balance missing [error]

Test frames
  TF11 several rules on different days, totals   TF12 weekly rule, every occurrence counted
  TF13 one planned movement                       TF14 rules and planned on the same day,
                                                       all types, order and totals
  TF15 no rules and no planned movements          TF16 only active rules are read [single]
  TF17 planned statuses: cancelled hidden [single] TF18 unknown category [single]
  TF19 month containing today: entries and balances from today on, balances also on days
       without entries
  TF20 horizon ending inside the month; month beyond the horizon [single]
  TF21 past month: empty, nothing read [single]
  TF22 projection not available [error]: movements still shown, with the reason
  TF23 no financial profile: default horizon of 30 days [single]
  Boundary frames (Boundary Value Analysis)
  TF24 horizon of 90 days (maximum of RF_CF_5): ends on 28 February 2027
  TF25 month of the next year inside the horizon
  TF26 horizon from the first day of the month: the last day is excluded
  TF27 today is the last day of the month
  TF28 month out of range [error]

The test cases of the TCS (TC_2.2.x, derived from the Category Partition of the Test Plan) are in
tests/category_partition/test_calendar_service.py.
"""

from calendar import monthrange
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.service.cashflow.recurrences import expand_occurrences
from tests.calendar.fakes import CATEGORIES, Stubs, balances, planned, rule


def category(id_category: int, name: str):
    return SimpleNamespace(id_category=id_category, name=name)


# --- expand_occurrences ---------------------------------------------------------------------


def test_tf01_monthly_rule_on_day_10_in_every_future_month():
    """SC_RF_CF_2: the gym expense appears on day 10 of every future month."""
    first = date(2026, 11, 10)
    for year, month in ((2026, 12), (2027, 1), (2027, 2)):
        start, stop = date(year, month, 1), date(year, month, monthrange(year, month)[1])
        assert expand_occurrences(first, "monthly", start, stop) == [date(year, month, 10)]


def test_tf02_monthly_rule_on_day_31_falls_on_last_day_of_shorter_months():
    first = date(2027, 1, 31)
    occurrences = expand_occurrences(first, "monthly", date(2027, 1, 1), date(2027, 5, 31))
    assert occurrences == [
        date(2027, 1, 31),
        date(2027, 2, 28),
        date(2027, 3, 31),
        date(2027, 4, 30),
        date(2027, 5, 31),
    ]


def test_tf03_weekly_rule_crossing_two_months():
    first = date(2026, 11, 27)  # Friday
    occurrences = expand_occurrences(first, "weekly", date(2026, 12, 1), date(2026, 12, 31))
    assert occurrences == [date(2026, 12, d) for d in (4, 11, 18, 25)]


@pytest.mark.parametrize(
    ("year", "expected"),
    [(2027, date(2027, 2, 28)), (2028, date(2028, 2, 29))],
)
def test_tf04_yearly_rule_on_february_29(year, expected):
    first = date(2024, 2, 29)
    start, stop = date(year, 2, 1), date(year, 2, monthrange(year, 2)[1])
    assert expand_occurrences(first, "yearly", start, stop) == [expected]


def test_tf05_yearly_rule_only_in_its_month():
    first = date(2026, 3, 15)
    assert expand_occurrences(first, "yearly", date(2027, 4, 1), date(2027, 4, 30)) == []
    assert expand_occurrences(first, "yearly", date(2027, 3, 1), date(2027, 3, 31)) == [
        date(2027, 3, 15)
    ]


def test_tf06_end_date_in_the_middle_of_the_period_stops_the_rule():
    first = date(2026, 12, 1)
    end = date(2026, 12, 15)
    occurrences = expand_occurrences(first, "weekly", date(2026, 12, 1), date(2026, 12, 31), end)
    assert occurrences == [date(2026, 12, 1), date(2026, 12, 8), date(2026, 12, 15)]


def test_tf07_no_occurrence_before_the_first_date():
    first = date(2027, 1, 10)
    assert expand_occurrences(first, "monthly", date(2026, 12, 1), date(2026, 12, 31)) == []


@pytest.mark.parametrize("first", [date(2026, 12, 1), date(2027, 6, 1)])
def test_tf08_unknown_frequency_is_rejected_even_outside_the_period(first):
    with pytest.raises(ValueError):
        expand_occurrences(first, "daily", date(2026, 12, 1), date(2026, 12, 31))


def test_tf09_rule_ended_before_the_period_has_no_occurrence():
    first = date(2026, 1, 10)
    end = date(2026, 11, 30)
    assert expand_occurrences(first, "monthly", date(2026, 12, 1), date(2026, 12, 31), end) == []


@pytest.mark.parametrize("frequency", ["weekly", "monthly", "yearly"])
def test_tf10_first_occurrence_on_the_last_day_of_the_period(frequency):
    first = date(2026, 12, 31)
    occurrences = expand_occurrences(first, frequency, date(2026, 12, 1), date(2026, 12, 31))
    assert occurrences == [first]


# --- CalendarService.get_calendar --------------------------------------------------------------

AS_OF = date(2026, 11, 30)  # "today": with the default 60-day horizon December is all inside


async def december(stubs: Stubs, as_of: date = AS_OF):
    """Calendar of December 2026 for user 1."""
    return await stubs.service.get_calendar(user_id=1, year=2026, month=12, as_of=as_of)


async def test_tf11_get_calendar_groups_entries_by_day_with_totals():
    stubs = Stubs(
        rules=[
            rule(),
            rule(
                id_recurring_rule=2,
                name="Stipendio",
                type="income",
                amount=Decimal("1500.00"),
                first_occurrence_date=date(2026, 10, 27),
                id_category=1,
            ),
            rule(
                id_recurring_rule=3,
                name="Netflix",
                amount=Decimal("12.99"),
                first_occurrence_date=date(2026, 1, 10),
                id_category=2,
            ),
        ],
        categories=[*CATEGORIES, category(1, "Stipendio"), category(2, "Abbonamenti")],
    )
    calendar = await december(stubs)

    assert stubs.rules.calls == [(1, "active")]
    assert stubs.planned.calls == [(1, date(2026, 12, 1), date(2026, 12, 31))]
    assert stubs.categories.calls == [1]
    assert calendar.month == "2026-12"
    assert calendar.total_income == Decimal("1500.00")
    assert calendar.total_expense == Decimal("62.99")

    assert [d.date for d in calendar.days] == [date(2026, 12, 10), date(2026, 12, 27)]
    day_10 = calendar.days[0]
    assert [(e.name, e.category_name) for e in day_10.entries] == [
        ("Netflix", "Abbonamenti"),
        ("Palestra", "Salute e Fitness"),
    ]
    assert day_10.total_expense == Decimal("62.99")
    assert day_10.total_income == Decimal("0.00")
    assert calendar.days[1].total_income == Decimal("1500.00")


async def test_tf12_get_calendar_counts_every_weekly_occurrence():
    stubs = Stubs(
        rules=[
            rule(
                frequency="weekly", amount=Decimal("20.00"), first_occurrence_date=date(2026, 12, 2)
            )
        ]
    )
    calendar = await december(stubs)

    assert len(calendar.days) == 5  # 2, 9, 16, 23, 30 December
    assert calendar.total_expense == Decimal("100.00")


async def test_tf13_get_calendar_shows_a_planned_movement_on_its_date():
    calendar = await december(Stubs(planned=[planned()]))

    assert [d.date for d in calendar.days] == [date(2026, 12, 20)]
    (entry,) = calendar.days[0].entries
    assert entry.source == "planned"
    assert entry.source_id == 1
    assert entry.name == "Dentista"
    assert entry.category_name == "Salute e Fitness"
    assert entry.frequency is None
    assert entry.is_installment is False
    assert calendar.total_expense == Decimal("150.00")


async def test_tf14_get_calendar_orders_a_day_by_type_then_name_with_the_totals():
    """Recurring and planned entries of the same day, goal allocations (RF_CG_1) included:
    incomes first, then expenses, then savings; by name within each type."""
    stubs = Stubs(
        rules=[
            rule(),
            rule(
                id_recurring_rule=2,
                name="Accantonamento Vacanze",
                type="saving",
                amount=Decimal("100.00"),
            ),
        ],
        planned=[
            planned(planned_date=date(2026, 12, 10)),
            planned(
                id_planned_transaction=2,
                name="Rimborso",
                type="income",
                amount=Decimal("80.00"),
                planned_date=date(2026, 12, 10),
            ),
        ],
    )
    calendar = await december(stubs)

    (day_10,) = calendar.days
    assert [(e.type, e.source, e.name) for e in day_10.entries] == [
        ("income", "planned", "Rimborso"),
        ("expense", "planned", "Dentista"),
        ("expense", "recurring", "Palestra"),
        ("saving", "recurring", "Accantonamento Vacanze"),
    ]
    assert day_10.total_income == calendar.total_income == Decimal("80.00")
    assert day_10.total_expense == calendar.total_expense == Decimal("200.00")
    assert day_10.total_saving == calendar.total_saving == Decimal("100.00")


async def test_tf15_get_calendar_without_movements_is_empty():
    calendar = await december(Stubs())

    assert calendar.days == []
    assert calendar.total_income == Decimal("0.00")
    assert calendar.total_expense == Decimal("0.00")
    assert calendar.total_saving == Decimal("0.00")


@pytest.mark.parametrize("status", ["suspended", "terminated"])
async def test_tf16_get_calendar_ignores_rules_that_are_not_active(status):
    calendar = await december(Stubs(rules=[rule(status=status)]))

    assert calendar.days == []


async def test_tf17_get_calendar_hides_only_the_cancelled_planned_movements():
    """Planned, pending (income to confirm) and recorded movements stay on their day."""
    stubs = Stubs(
        planned=[
            planned(id_planned_transaction=1, name="Dentista", planned_date=date(2026, 12, 3)),
            planned(
                id_planned_transaction=2,
                name="Rimborso da confermare",
                type="income",
                status="pending_confirmation",
                planned_date=date(2026, 12, 3),
            ),
            planned(id_planned_transaction=3, name="Registrata", status="recorded"),
            planned(id_planned_transaction=4, name="Annullata", status="cancelled"),
        ]
    )
    calendar = await december(stubs)

    names = [e.name for d in calendar.days for e in d.entries]
    assert names == ["Rimborso da confermare", "Dentista", "Registrata"]


async def test_tf18_get_calendar_with_an_unknown_category_has_no_category_name():
    calendar = await december(Stubs(rules=[rule(id_category=99)]))

    (entry,) = calendar.days[0].entries
    assert entry.id_category == 99
    assert entry.category_name is None


async def test_tf19_get_calendar_shows_entries_and_balance_from_today_on():
    """RF_CG_1: selecting a day shows its entries and the balance expected at the end of the
    day, also on the days without entries; the days before today are empty."""
    today = date(2026, 12, 15)
    projection = balances(today, *(f"{1000 - 10 * i}.00" for i in range(60)))
    stubs = Stubs(
        rules=[rule(), rule(id_recurring_rule=2, first_occurrence_date=date(2026, 11, 20))],
        planned=[planned(planned_date=date(2026, 12, 14)), planned(id_planned_transaction=2)],
        daily_balances=projection,
    )
    calendar = await december(stubs, as_of=today)

    assert (calendar.horizon_start, calendar.horizon_end) == (today, date(2027, 2, 12))
    assert stubs.planned.calls == [(1, today, date(2026, 12, 31))]
    assert stubs.cash_flow.calls == [(1, today)]
    # 10 (rule) and 14 (planned) are before today; 20 has the rule and the planned movement.
    assert [d.date for d in calendar.days] == [date(2026, 12, 20)]
    assert calendar.total_expense == Decimal("200.00")
    assert [b.date for b in calendar.daily_balances] == [date(2026, 12, d) for d in range(15, 32)]
    assert calendar.daily_balances[0].balance == Decimal("1000.00")
    assert calendar.daily_balances[-1].balance == Decimal("840.00")  # 31 December
    assert calendar.forecast_unavailable_reason is None


async def test_tf20_get_calendar_stops_at_the_end_of_the_horizon():
    """A 30-day horizon from 20 November ends on 19 December: the gym on the 10th is shown,
    the dentist on the 20th is not; January is beyond the horizon and nothing is read."""
    today = date(2026, 11, 20)
    stubs = Stubs(
        rules=[rule()],
        planned=[planned()],
        horizon_days=30,
        daily_balances=balances(today, *(["500.00"] * 30)),
    )
    calendar = await december(stubs, as_of=today)

    assert calendar.horizon_end == date(2026, 12, 19)
    assert [d.date for d in calendar.days] == [date(2026, 12, 10)]
    assert [b.date for b in calendar.daily_balances] == [date(2026, 12, d) for d in range(1, 20)]

    january_stubs = Stubs(rules=[rule()], horizon_days=30)
    january = await january_stubs.service.get_calendar(user_id=1, year=2027, month=1, as_of=today)
    assert january.days == []
    assert january.daily_balances == []
    assert january.forecast_unavailable_reason is None
    assert not january_stubs.read_movements


async def test_tf21_get_calendar_of_a_past_month_is_empty():
    stubs = Stubs(rules=[rule(first_occurrence_date=date(2026, 1, 10))], planned=[planned()])
    calendar = await stubs.service.get_calendar(user_id=1, year=2026, month=10, as_of=AS_OF)

    assert calendar.days == []
    assert calendar.daily_balances == []
    assert calendar.forecast_unavailable_reason is None
    assert stubs.profiles.calls == [1]
    assert not stubs.read_movements


async def test_tf22_get_calendar_without_a_projection_still_shows_the_movements():
    reason = "Inserisci il saldo iniziale per calcolare la proiezione."
    calendar = await december(Stubs(rules=[rule()], planned=[planned()], error=reason))

    assert [d.date for d in calendar.days] == [date(2026, 12, 10), date(2026, 12, 20)]
    assert calendar.daily_balances == []
    assert calendar.forecast_unavailable_reason == reason


async def test_tf23_get_calendar_without_a_profile_uses_the_default_horizon_of_30_days():
    reason = "Completa il profilo finanziario per calcolare la proiezione."
    stubs = Stubs(rules=[rule()], planned=[planned()], horizon_days=None, error=reason)
    calendar = await december(stubs)

    assert calendar.horizon_end == date(2026, 12, 29)
    assert [d.date for d in calendar.days] == [date(2026, 12, 10), date(2026, 12, 20)]
    assert calendar.forecast_unavailable_reason == reason


async def test_tf24_get_calendar_with_a_horizon_of_90_days():
    today = date(2026, 12, 1)
    stubs = Stubs(
        rules=[rule()], horizon_days=90, daily_balances=balances(today, *(["700.00"] * 90))
    )
    february = await stubs.service.get_calendar(user_id=1, year=2027, month=2, as_of=today)

    assert (february.horizon_start, february.horizon_end) == (today, date(2027, 2, 28))
    assert [d.date for d in february.days] == [date(2027, 2, 10)]
    assert [b.date for b in february.daily_balances] == [date(2027, 2, d) for d in range(1, 29)]


async def test_tf25_get_calendar_of_a_month_of_the_next_year():
    stubs = Stubs(
        rules=[rule()],
        planned=[planned(planned_date=date(2027, 1, 15))],
        daily_balances=balances(AS_OF, *(["500.00"] * 60)),
    )
    january = await stubs.service.get_calendar(user_id=1, year=2027, month=1, as_of=AS_OF)

    assert january.month == "2027-01"
    assert january.horizon_end == date(2027, 1, 28)
    assert [d.date for d in january.days] == [date(2027, 1, 10), date(2027, 1, 15)]
    assert stubs.planned.calls == [(1, date(2027, 1, 1), date(2027, 1, 28))]


async def test_tf26_get_calendar_from_the_first_day_excludes_the_last_day():
    today = date(2026, 12, 1)  # 30 days: from 1 to 30 December
    stubs = Stubs(
        rules=[rule(first_occurrence_date=date(2026, 11, 30))],
        planned=[planned(planned_date=date(2026, 12, 31))],
        horizon_days=30,
        daily_balances=balances(today, *(["500.00"] * 30)),
    )
    calendar = await december(stubs, as_of=today)

    assert calendar.horizon_end == date(2026, 12, 30)
    assert [d.date for d in calendar.days] == [date(2026, 12, 30)]
    assert len(calendar.daily_balances) == 30


async def test_tf27_get_calendar_when_today_is_the_last_day_of_the_month():
    stubs = Stubs(
        rules=[rule(first_occurrence_date=date(2026, 10, 30))],
        planned=[planned(planned_date=date(2026, 11, 29))],  # yesterday: not shown
        daily_balances=balances(AS_OF, *(["500.00"] * 60)),
    )
    november = await stubs.service.get_calendar(user_id=1, year=2026, month=11, as_of=AS_OF)

    assert [d.date for d in november.days] == [AS_OF]
    assert [b.date for b in november.daily_balances] == [AS_OF]
    assert stubs.planned.calls == [(1, AS_OF, AS_OF)]


async def test_tf28_get_calendar_of_a_month_out_of_range():
    stubs = Stubs(rules=[rule()], planned=[planned()])

    with pytest.raises(ValueError):
        await stubs.service.get_calendar(user_id=1, year=2026, month=13, as_of=AS_OF)
    assert not stubs.read_movements
