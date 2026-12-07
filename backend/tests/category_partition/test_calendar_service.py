"""Unit testing e Category Partition di CalendarService.get_calendar (TCS, SS9, TC_2.2.x)
UC_RF_CG_1 - SS9 (RF_CG_1, RF_CF_5)

Ogni caso è identificato dal Test Case ID della Test Case Specification; categorie, scelte,
vincoli e test frame sono nel Test Plan (Unit Test Cases → SS9 → CalendarService). DAO di SS3,
profilo finanziario e Cash Flow Engine sono sostituiti dagli stub di tests/calendar/fakes.py.
Altri test del calendario (valori limite, expand_occurrences): tests/calendar/.
"""

from datetime import date
from decimal import Decimal

import pytest

from tests.calendar.fakes import Stubs, balances, planned, rule

AS_OF = date(2026, 11, 30)  # orizzonte di 60 giorni: fino al 28/01/2027, dicembre tutto dentro


async def december(stubs: Stubs, as_of: date = AS_OF):
    return await stubs.service.get_calendar(1, 2026, 12, as_of)


def tc(code: str):
    return pytest.mark.parametrize("tc", [pytest.param(None, id=code)])


class TestCalendarService:
    """Test Driver per CalendarService.get_calendar."""

    @tc("TC_2.2.1")
    async def test_get_calendar_month_out_of_range(self, tc):
        stubs = Stubs(rules=[rule()], planned=[planned()])

        with pytest.raises(ValueError):
            await stubs.service.get_calendar(1, 2026, 13, AS_OF)
        assert not stubs.read_movements

    @tc("TC_2.2.2")
    async def test_get_calendar_month_outside_the_horizon(self, tc):
        today = date(2026, 11, 20)  # 30 giorni: fino al 19/12/2026
        stubs = Stubs(rules=[rule()], planned=[planned()], horizon_days=30)

        january = await stubs.service.get_calendar(1, 2027, 1, today)

        assert january.days == []
        assert january.daily_balances == []
        assert january.forecast_unavailable_reason is None
        assert not stubs.read_movements

    @tc("TC_2.2.3")
    async def test_get_calendar_month_containing_today(self, tc):
        today = date(2026, 12, 15)
        stubs = Stubs(
            rules=[rule(), rule(id_recurring_rule=2, first_occurrence_date=date(2026, 11, 20))],
            planned=[planned(planned_date=date(2026, 12, 14)), planned(id_planned_transaction=2)],
            daily_balances=balances(today, *(f"{1000 - 10 * i}.00" for i in range(60))),
        )

        calendar = await december(stubs, today)

        assert (calendar.horizon_start, calendar.horizon_end) == (today, date(2027, 2, 12))
        assert stubs.planned.calls == [(1, today, date(2026, 12, 31))]
        assert [d.date for d in calendar.days] == [date(2026, 12, 20)]
        assert calendar.total_expense == Decimal("200.00")
        assert [b.date for b in calendar.daily_balances] == [
            date(2026, 12, d) for d in range(15, 32)
        ]
        assert calendar.daily_balances[0].balance == Decimal("1000.00")
        assert calendar.daily_balances[-1].balance == Decimal("840.00")

    @tc("TC_2.2.4")
    async def test_get_calendar_entries_of_the_same_day(self, tc):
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

    @tc("TC_2.2.5")
    async def test_get_calendar_month_containing_the_end_of_the_horizon(self, tc):
        today = date(2026, 11, 20)  # 30 giorni: fino al 19/12/2026
        stubs = Stubs(
            rules=[rule()],
            planned=[planned()],
            horizon_days=30,
            daily_balances=balances(today, *(["500.00"] * 30)),
        )

        calendar = await december(stubs, today)

        assert calendar.horizon_end == date(2026, 12, 19)
        assert [d.date for d in calendar.days] == [date(2026, 12, 10)]
        assert [b.date for b in calendar.daily_balances] == [
            date(2026, 12, d) for d in range(1, 20)
        ]

    @tc("TC_2.2.6")
    async def test_get_calendar_entries_not_active_or_cancelled(self, tc):
        stubs = Stubs(
            rules=[
                rule(status="suspended"),
                rule(id_recurring_rule=2, name="Netflix", status="terminated"),
            ],
            planned=[
                planned(id_planned_transaction=1, planned_date=date(2026, 12, 3)),
                planned(
                    id_planned_transaction=2,
                    name="Rimborso da confermare",
                    type="income",
                    status="pending_confirmation",
                    planned_date=date(2026, 12, 3),
                ),
                planned(id_planned_transaction=3, name="Registrata", status="recorded"),
                planned(id_planned_transaction=4, name="Annullata", status="cancelled"),
            ],
        )

        calendar = await december(stubs)

        names = [e.name for d in calendar.days for e in d.entries]
        assert names == ["Rimborso da confermare", "Dentista", "Registrata"]

    @tc("TC_2.2.7")
    async def test_get_calendar_projection_not_available(self, tc):
        reason = "Inserisci il saldo iniziale per calcolare la proiezione."

        calendar = await december(Stubs(rules=[rule()], planned=[planned()], error=reason))

        assert [d.date for d in calendar.days] == [date(2026, 12, 10), date(2026, 12, 20)]
        assert calendar.daily_balances == []
        assert calendar.forecast_unavailable_reason == reason

    @tc("TC_2.2.8")
    async def test_get_calendar_without_financial_profile(self, tc):
        reason = "Completa il profilo finanziario per calcolare la proiezione."
        stubs = Stubs(rules=[rule()], planned=[planned()], horizon_days=None, error=reason)

        calendar = await december(stubs)

        assert calendar.horizon_end == date(2026, 12, 29)
        assert [d.date for d in calendar.days] == [date(2026, 12, 10), date(2026, 12, 20)]
        assert calendar.forecast_unavailable_reason == reason
