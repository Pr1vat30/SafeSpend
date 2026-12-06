"""Unit testing e Category Partition per CalendarService.get_calendar
UC_RF_CG_1 - SS9 (RF_CG_1, RF_CF_5)

Specifica Category Partition completa nel docstring di tests/calendar/test_calendar_service.py
(TF01-TF23, test in main). Qui i frame aggiunti sui valori limite dell'orizzonte e del mese:

Categorie aggiunte
  horizon_days      90 (massimo di RF_CF_5)
  mese vs orizzonte  mese dell'anno successivo | oggi = primo giorno del mese
                    | oggi = ultimo giorno del mese
  month             1-12 | fuori intervallo [error]

Test frame
  TF24 orizzonte di 90 giorni: termina il 28/02/2027, febbraio incluso fino al 28
  TF25 mese dell'anno successivo (gennaio 2027) dentro l'orizzonte di 60 giorni
  TF26 orizzonte di 30 giorni dal primo del mese: l'ultimo giorno del mese è escluso
  TF27 oggi è l'ultimo giorno del mese: un solo giorno del mese nell'orizzonte
  TF28 mese 13 [error]: ValueError, nessun movimento letto

ID provvisori TC_2.2.<TF>: da allineare alla numerazione del TCS.
"""

from datetime import date
from decimal import Decimal

import pytest

from tests.calendar.fakes import Stubs, balances, planned, rule


class TestCalendarService:
    """Test Driver per CalendarService.get_calendar (stub di DAO, profilo e Cash Flow Engine)."""

    @pytest.mark.parametrize("tc", [pytest.param(None, id="TC_2.2.24")])
    async def test_get_calendar_horizon_90_days(self, tc):
        today = date(2026, 12, 1)
        stubs = Stubs(
            rules=[rule()],
            horizon_days=90,
            daily_balances=balances(today, *(["700.00"] * 90)),
        )

        february = await stubs.service.get_calendar(1, 2027, 2, today)

        assert (february.horizon_start, february.horizon_end) == (today, date(2027, 2, 28))
        assert [d.date for d in february.days] == [date(2027, 2, 10)]
        assert [b.date for b in february.daily_balances] == [date(2027, 2, d) for d in range(1, 29)]
        assert february.forecast_unavailable_reason is None

    @pytest.mark.parametrize("tc", [pytest.param(None, id="TC_2.2.25")])
    async def test_get_calendar_month_of_the_next_year(self, tc):
        today = date(2026, 11, 30)  # 60 giorni: fino al 28/01/2027
        stubs = Stubs(
            rules=[rule()],
            planned=[planned(planned_date=date(2027, 1, 15))],
            daily_balances=balances(today, *(["500.00"] * 60)),
        )

        january = await stubs.service.get_calendar(1, 2027, 1, today)

        assert january.month == "2027-01"
        assert january.horizon_end == date(2027, 1, 28)
        assert [d.date for d in january.days] == [date(2027, 1, 10), date(2027, 1, 15)]
        assert january.total_expense == Decimal("200.00")
        assert stubs.planned.calls == [(1, date(2027, 1, 1), date(2027, 1, 28))]
        assert january.daily_balances[-1].date == date(2027, 1, 28)

    @pytest.mark.parametrize("tc", [pytest.param(None, id="TC_2.2.26")])
    async def test_get_calendar_horizon_from_the_first_day_excludes_the_last(self, tc):
        today = date(2026, 12, 1)  # 30 giorni: dall'1 al 30 dicembre
        stubs = Stubs(
            rules=[rule(first_occurrence_date=date(2026, 11, 30))],  # mensile, il 30
            planned=[planned(planned_date=date(2026, 12, 31))],
            horizon_days=30,
            daily_balances=balances(today, *(["500.00"] * 30)),
        )

        december = await stubs.service.get_calendar(1, 2026, 12, today)

        assert december.horizon_end == date(2026, 12, 30)
        assert [d.date for d in december.days] == [date(2026, 12, 30)]
        assert [b.date for b in december.daily_balances][-1] == date(2026, 12, 30)
        assert len(december.daily_balances) == 30

    @pytest.mark.parametrize("tc", [pytest.param(None, id="TC_2.2.27")])
    async def test_get_calendar_today_is_the_last_day_of_the_month(self, tc):
        today = date(2026, 11, 30)
        stubs = Stubs(
            rules=[rule(first_occurrence_date=date(2026, 10, 30))],  # mensile, il 30
            planned=[planned(planned_date=date(2026, 11, 29))],  # ieri: non mostrato
            daily_balances=balances(today, *(["500.00"] * 60)),
        )

        november = await stubs.service.get_calendar(1, 2026, 11, today)

        assert [d.date for d in november.days] == [today]
        assert [b.date for b in november.daily_balances] == [today]
        assert stubs.planned.calls == [(1, today, today)]

    @pytest.mark.parametrize("tc", [pytest.param(None, id="TC_2.2.28")])
    async def test_get_calendar_invalid_month(self, tc):
        stubs = Stubs(rules=[rule()], planned=[planned()])

        with pytest.raises(ValueError):
            await stubs.service.get_calendar(1, 2026, 13, date(2026, 11, 30))
        assert not stubs.read_movements
