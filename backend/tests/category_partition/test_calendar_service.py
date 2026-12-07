"""Unit testing e Category Partition per expand_occurrences e CalendarService.get_calendar
UC_RF_CG_1 - SS9 (RF_CG_1, RF_CF_2, RF_CF_5)

DAO di SS3, profilo finanziario e Cash Flow Engine sono sostituiti dagli stub di
tests/calendar/fakes.py. TF01-TF23 riprendono i test di tests/calendar/test_calendar_service.py
(in main); TF24-TF28 sono i frame aggiunti sui valori limite.

expand_occurrences(first, frequency, start, stop, end)
  Categorie
    frequency       weekly | monthly | yearly | sconosciuta [error]
    first           prima del periodo | ultimo giorno del periodo | dopo il periodo [single]
    end             assente | dentro il periodo | prima del periodo [single]
    giorno del mese 1-28 | 29-31 in un mese più corto | 29 febbraio (bisestile)
  Test frame
    TF01 mensile, giorno 1-28 (SC_RF_CF_2)    TF02 mensile il 31 nei mesi più corti
    TF03 settimanale su due mesi              TF04 annuale il 29 febbraio
    TF05 annuale fuori dal suo mese           TF06 fine dentro il periodo
    TF07 prima occorrenza dopo il periodo [single]
    TF08 frequenza sconosciuta [error]        TF09 fine prima del periodo [single]
    TF10 prima occorrenza l'ultimo giorno del periodo

CalendarService.get_calendar(user_id, year, month, as_of)
  Categorie (ambiente)
    regole          nessuna | una | più nello stesso giorno | settimanale | non attiva [single]
    pianificati     nessuno | uno | stesso giorno delle regole
                    | planned, pending_confirmation, recorded | cancelled [single]
    tipo            income | expense | saving
    categoria       visibile | sconosciuta [single]
    orizzonte       30 | 60 | 90 giorni (massimo di RF_CF_5) | nessun profilo (30) [single]
    mese            passato [single] | contiene oggi | dentro l'orizzonte | anno successivo
                    | contiene la fine dell'orizzonte | oltre l'orizzonte [single]
                    | oggi = primo o ultimo giorno del mese | fuori intervallo [error]
    proiezione      disponibile | profilo o saldo iniziale mancante [error]
  Test frame
    TF11 più regole in giorni diversi, totali      TF12 regola settimanale
    TF13 una spesa pianificata                     TF14 regole e pianificati nello stesso
                                                        giorno: ordine e totali
    TF15 nessun movimento                          TF16 solo regole attive [single]
    TF17 pianificati annullati nascosti [single]   TF18 categoria sconosciuta [single]
    TF19 mese che contiene oggi: voci e saldi da oggi, saldi anche nei giorni senza voci
    TF20 orizzonte che finisce nel mese; mese oltre l'orizzonte [single]
    TF21 mese passato [single]                     TF22 proiezione non disponibile [error]
    TF23 nessun profilo: orizzonte di 30 giorni [single]
    TF24 orizzonte di 90 giorni: termina il 28/02/2027, febbraio incluso fino al 28
    TF25 mese dell'anno successivo (gennaio 2027) dentro l'orizzonte di 60 giorni
    TF26 orizzonte di 30 giorni dal primo del mese: l'ultimo giorno del mese è escluso
    TF27 oggi è l'ultimo giorno del mese: un solo giorno del mese nell'orizzonte
    TF28 mese 13 [error]: ValueError, nessun movimento letto

ID provvisori TC_2.2.<TF>: da allineare alla numerazione del TCS.
"""

from calendar import monthrange
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.service.cashflow.recurrences import expand_occurrences
from tests.calendar.fakes import CATEGORIES, Stubs, balances, planned, rule

AS_OF = date(2026, 11, 30)  # con l'orizzonte di 60 giorni dicembre è tutto dentro


def category(id_category: int, name: str):
    return SimpleNamespace(id_category=id_category, name=name)


def month(year: int, number: int) -> tuple[date, date]:
    return date(year, number, 1), date(year, number, monthrange(year, number)[1])


async def december(stubs: Stubs, as_of: date = AS_OF):
    """Calendario di dicembre 2026 dell'utente 1."""
    return await stubs.service.get_calendar(user_id=1, year=2026, month=12, as_of=as_of)


def tc(code: str):
    return pytest.mark.parametrize("tc", [pytest.param(None, id=code)])


class TestExpandOccurrences:
    """Test Driver per expand_occurrences (funzione condivisa con il Cash Flow Engine)."""

    @tc("TC_2.2.1")
    def test_expand_occurrences_monthly_on_day_10(self, tc):
        first = date(2026, 11, 10)
        for year, number in ((2026, 12), (2027, 1), (2027, 2)):
            start, stop = month(year, number)
            assert expand_occurrences(first, "monthly", start, stop) == [date(year, number, 10)]

    @tc("TC_2.2.2")
    def test_expand_occurrences_monthly_on_day_31(self, tc):
        occurrences = expand_occurrences(
            date(2027, 1, 31), "monthly", date(2027, 1, 1), date(2027, 5, 31)
        )
        assert occurrences == [
            date(2027, 1, 31),
            date(2027, 2, 28),
            date(2027, 3, 31),
            date(2027, 4, 30),
            date(2027, 5, 31),
        ]

    @tc("TC_2.2.3")
    def test_expand_occurrences_weekly_across_two_months(self, tc):
        occurrences = expand_occurrences(date(2026, 11, 27), "weekly", *month(2026, 12))
        assert occurrences == [date(2026, 12, d) for d in (4, 11, 18, 25)]

    @tc("TC_2.2.4")
    def test_expand_occurrences_yearly_on_february_29(self, tc):
        first = date(2024, 2, 29)
        assert expand_occurrences(first, "yearly", *month(2027, 2)) == [date(2027, 2, 28)]
        assert expand_occurrences(first, "yearly", *month(2028, 2)) == [date(2028, 2, 29)]

    @tc("TC_2.2.5")
    def test_expand_occurrences_yearly_only_in_its_month(self, tc):
        first = date(2026, 3, 15)
        assert expand_occurrences(first, "yearly", *month(2027, 4)) == []
        assert expand_occurrences(first, "yearly", *month(2027, 3)) == [date(2027, 3, 15)]

    @tc("TC_2.2.6")
    def test_expand_occurrences_end_inside_the_period(self, tc):
        occurrences = expand_occurrences(
            date(2026, 12, 1), "weekly", *month(2026, 12), date(2026, 12, 15)
        )
        assert occurrences == [date(2026, 12, 1), date(2026, 12, 8), date(2026, 12, 15)]

    @tc("TC_2.2.7")
    def test_expand_occurrences_first_after_the_period(self, tc):
        assert expand_occurrences(date(2027, 1, 10), "monthly", *month(2026, 12)) == []

    @tc("TC_2.2.8")
    def test_expand_occurrences_unknown_frequency(self, tc):
        for first in (date(2026, 12, 1), date(2027, 6, 1)):
            with pytest.raises(ValueError):
                expand_occurrences(first, "daily", *month(2026, 12))

    @tc("TC_2.2.9")
    def test_expand_occurrences_end_before_the_period(self, tc):
        occurrences = expand_occurrences(
            date(2026, 1, 10), "monthly", *month(2026, 12), date(2026, 11, 30)
        )
        assert occurrences == []

    @tc("TC_2.2.10")
    def test_expand_occurrences_first_on_the_last_day_of_the_period(self, tc):
        first = date(2026, 12, 31)
        for frequency in ("weekly", "monthly", "yearly"):
            assert expand_occurrences(first, frequency, *month(2026, 12)) == [first]


class TestCalendarService:
    """Test Driver per CalendarService.get_calendar (stub di DAO, profilo e Cash Flow Engine)."""

    @tc("TC_2.2.11")
    async def test_get_calendar_entries_by_day_with_totals(self, tc):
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

    @tc("TC_2.2.12")
    async def test_get_calendar_weekly_rule(self, tc):
        weekly = rule(
            frequency="weekly", amount=Decimal("20.00"), first_occurrence_date=date(2026, 12, 2)
        )

        calendar = await december(Stubs(rules=[weekly]))

        assert [d.date for d in calendar.days] == [date(2026, 12, d) for d in (2, 9, 16, 23, 30)]
        assert calendar.total_expense == Decimal("100.00")

    @tc("TC_2.2.13")
    async def test_get_calendar_one_planned_movement(self, tc):
        calendar = await december(Stubs(planned=[planned()]))

        assert [d.date for d in calendar.days] == [date(2026, 12, 20)]
        (entry,) = calendar.days[0].entries
        assert (entry.source, entry.source_id, entry.name) == ("planned", 1, "Dentista")
        assert entry.category_name == "Salute e Fitness"
        assert entry.frequency is None
        assert entry.is_installment is False
        assert calendar.total_expense == Decimal("150.00")

    @tc("TC_2.2.14")
    async def test_get_calendar_order_of_a_day_and_totals(self, tc):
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

    @tc("TC_2.2.15")
    async def test_get_calendar_without_movements(self, tc):
        calendar = await december(Stubs())

        assert calendar.days == []
        assert calendar.total_income == Decimal("0.00")
        assert calendar.total_expense == Decimal("0.00")
        assert calendar.total_saving == Decimal("0.00")

    @tc("TC_2.2.16")
    async def test_get_calendar_only_active_rules(self, tc):
        for status in ("suspended", "terminated"):
            calendar = await december(Stubs(rules=[rule(status=status)]))

            assert calendar.days == []

    @tc("TC_2.2.17")
    async def test_get_calendar_cancelled_planned_hidden(self, tc):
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

    @tc("TC_2.2.18")
    async def test_get_calendar_unknown_category(self, tc):
        calendar = await december(Stubs(rules=[rule(id_category=99)]))

        (entry,) = calendar.days[0].entries
        assert entry.id_category == 99
        assert entry.category_name is None

    @tc("TC_2.2.19")
    async def test_get_calendar_month_containing_today(self, tc):
        today = date(2026, 12, 15)
        stubs = Stubs(
            rules=[rule(), rule(id_recurring_rule=2, first_occurrence_date=date(2026, 11, 20))],
            planned=[planned(planned_date=date(2026, 12, 14)), planned(id_planned_transaction=2)],
            daily_balances=balances(today, *(f"{1000 - 10 * i}.00" for i in range(60))),
        )

        calendar = await december(stubs, as_of=today)

        assert (calendar.horizon_start, calendar.horizon_end) == (today, date(2027, 2, 12))
        assert stubs.planned.calls == [(1, today, date(2026, 12, 31))]
        assert stubs.cash_flow.calls == [(1, today)]
        assert [d.date for d in calendar.days] == [date(2026, 12, 20)]
        assert calendar.total_expense == Decimal("200.00")
        assert [b.date for b in calendar.daily_balances] == [
            date(2026, 12, d) for d in range(15, 32)
        ]
        assert calendar.daily_balances[0].balance == Decimal("1000.00")
        assert calendar.daily_balances[-1].balance == Decimal("840.00")
        assert calendar.forecast_unavailable_reason is None

    @tc("TC_2.2.20")
    async def test_get_calendar_horizon_ends_inside_the_month(self, tc):
        today = date(2026, 11, 20)  # 30 giorni: fino al 19/12/2026
        stubs = Stubs(
            rules=[rule()],
            planned=[planned()],
            horizon_days=30,
            daily_balances=balances(today, *(["500.00"] * 30)),
        )
        january_stubs = Stubs(rules=[rule()], horizon_days=30)

        calendar = await december(stubs, as_of=today)
        january = await january_stubs.service.get_calendar(1, 2027, 1, today)

        assert calendar.horizon_end == date(2026, 12, 19)
        assert [d.date for d in calendar.days] == [date(2026, 12, 10)]
        assert [b.date for b in calendar.daily_balances] == [
            date(2026, 12, d) for d in range(1, 20)
        ]
        assert january.days == []
        assert january.daily_balances == []
        assert january.forecast_unavailable_reason is None
        assert not january_stubs.read_movements

    @tc("TC_2.2.21")
    async def test_get_calendar_past_month(self, tc):
        stubs = Stubs(rules=[rule(first_occurrence_date=date(2026, 1, 10))], planned=[planned()])

        calendar = await stubs.service.get_calendar(1, 2026, 10, AS_OF)

        assert calendar.days == []
        assert calendar.daily_balances == []
        assert calendar.forecast_unavailable_reason is None
        assert stubs.profiles.calls == [1]
        assert not stubs.read_movements

    @tc("TC_2.2.22")
    async def test_get_calendar_projection_not_available(self, tc):
        reason = "Inserisci il saldo iniziale per calcolare la proiezione."

        calendar = await december(Stubs(rules=[rule()], planned=[planned()], error=reason))

        assert [d.date for d in calendar.days] == [date(2026, 12, 10), date(2026, 12, 20)]
        assert calendar.daily_balances == []
        assert calendar.forecast_unavailable_reason == reason

    @tc("TC_2.2.23")
    async def test_get_calendar_without_profile_default_horizon(self, tc):
        reason = "Completa il profilo finanziario per calcolare la proiezione."
        stubs = Stubs(rules=[rule()], planned=[planned()], horizon_days=None, error=reason)

        calendar = await december(stubs)

        assert calendar.horizon_end == date(2026, 12, 29)
        assert [d.date for d in calendar.days] == [date(2026, 12, 10), date(2026, 12, 20)]
        assert calendar.forecast_unavailable_reason == reason

    @tc("TC_2.2.24")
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

    @tc("TC_2.2.25")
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

    @tc("TC_2.2.26")
    async def test_get_calendar_horizon_from_the_first_day_excludes_the_last(self, tc):
        today = date(2026, 12, 1)  # 30 giorni: dall'1 al 30 dicembre
        stubs = Stubs(
            rules=[rule(first_occurrence_date=date(2026, 11, 30))],  # mensile, il 30
            planned=[planned(planned_date=date(2026, 12, 31))],
            horizon_days=30,
            daily_balances=balances(today, *(["500.00"] * 30)),
        )

        calendar = await december(stubs, as_of=today)

        assert calendar.horizon_end == date(2026, 12, 30)
        assert [d.date for d in calendar.days] == [date(2026, 12, 30)]
        assert [b.date for b in calendar.daily_balances][-1] == date(2026, 12, 30)
        assert len(calendar.daily_balances) == 30

    @tc("TC_2.2.27")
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

    @tc("TC_2.2.28")
    async def test_get_calendar_invalid_month(self, tc):
        stubs = Stubs(rules=[rule()], planned=[planned()])

        with pytest.raises(ValueError):
            await stubs.service.get_calendar(1, 2026, 13, date(2026, 11, 30))
        assert not stubs.read_movements
