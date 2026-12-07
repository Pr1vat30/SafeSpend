"""Unit testing e Category Partition per EngineFinancialData
UC_RF_PRE_5 - SS7 (RF_PRE_5, RF_PRE_2 e RF_PRE_3 tramite l'assistente, RNF_AF_1)

Cash Flow Engine (SS2), What-if Simulator e Alternative Simulator (SS6) sono sostituiti da stub.
TF01-TF07 riprendono i test di tests/assistant/test_engine_data.py (in main), di cui si usano
gli stub; TF08-TF10 sono i frame aggiunti, con uno stub dell'AlternativeSimulator che registra la
richiesta ricevuta e restituisce le opzioni preparate dal test.

situation(id_user, today)
  Categorie (ambiente)
    proiezione        disponibile | profilo o saldo iniziale mancante [error]
    regole di entrata nessuna [single] | una con occorrenza dopo oggi
    uscite            spesa pianificata | entrata pianificata (non è un'uscita) | regola di spesa
                      | accantonamento | regola di entrata (non è un'uscita)
                      | occorrenza già registrata dallo Scheduler (non contata)
  Test frame
    TF01 valori della proiezione, prossima entrata e totale delle uscite
    TF02 nessuna regola di entrata: nessuna prossima entrata [single]
    TF03 proiezione non disponibile [error]: l'errore del motore arriva agli strumenti

simulate_expense(id_user, today, amount, expense_date)
  Categorie (ambiente)
    simulatore        accetta la spesa | rifiuta data o importo [error]
                      | profilo o saldo iniziale mancante [error]
  Test frame
    TF04 proiezione senza e con la spesa, sulla stessa lettura dei dati
    TF05 il simulatore rifiuta la spesa [error]
    TF06 profilo o saldo iniziale mancante [error]

compare_alternatives(id_user, today, request)
  Categorie
    simulatore        configurato | assente [error]
    postponed_date    assente (posticipo alla prossima entrata) | data indicata
    rate              assenti | 12 rate con TAEG
    esito motore      opzioni calcolate | ConflictError (saldo iniziale mancante) [error]
  Test frame
    TF07 Alternative Simulator non configurato [error]: FinancialDataUnavailableError
    TF08 posticipo alla prossima entrata, senza rate: richiesta senza categoria, oggi come data
         della spesa; opzioni immediate e postponed convertite
    TF09 posticipo a una data, 12 rate al 5,90%: rate, TAEG e importo della rata nell'esito
    TF10 il simulatore solleva ConflictError [error]: l'errore arriva agli strumenti

ID provvisori TC_7.4.<TF>: da allineare alla numerazione del TCS.
"""

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.core.exceptions import ConflictError
from app.service.assistant.engine_data import EngineFinancialData
from app.service.assistant.financial_data import (
    AlternativesRequest,
    FinancialDataUnavailableError,
    ProjectionSummary,
)
from app.service.cashflow.cashflow_service import CashFlowResult, HypotheticalExpense
from tests.assistant.test_engine_data import (
    DENTIST,
    GOAL,
    GYM,
    HORIZON_END,
    REFUND,
    RENT,
    SALARY,
    SETUP_MISSING,
    FakeCashFlow,
    FakeReader,
    FakeSimulator,
    adapter,
    projection,
)

TODAY = date(2026, 11, 20)
NEXT_INCOME = date(2026, 11, 27)
CRITICAL = date(2026, 11, 30)
D = Decimal


def option(mode, payment_date, minimum, total, **extra):
    """Opzione come PaymentOptionRead: solo i campi letti da EngineFinancialData."""
    summary = SimpleNamespace(
        minimum_balance=D(minimum),
        critical_date=CRITICAL,
        safe_to_spend=D("0.00"),
        risk_level="Attenzione",
    )
    values = {"installments": None, "installment_amount": None, "taeg": None}
    return SimpleNamespace(
        mode=mode,
        payment_date=payment_date,
        projection=summary,
        total_cost=D(total),
        active_installments_in_month=D("0.00"),
        **(values | extra),
    )


class StubAlternativeSimulator:
    def __init__(self, options=(), error=None):
        self.options = list(options)
        self.error = error
        self.calls = []

    async def compare_alternatives(self, id_user, data, today, *, check_category=True):
        self.calls.append((id_user, data, today, check_category))
        if self.error:
            raise self.error
        return SimpleNamespace(options=self.options)


def engine(simulator) -> EngineFinancialData:
    return EngineFinancialData(None, None, None, alternatives=simulator)


def tc(code: str):
    return pytest.mark.parametrize("tc", [pytest.param(None, id=code)])


class TestEngineFinancialData:
    """Test Driver per EngineFinancialData (situation, simulate_expense, compare_alternatives)."""

    @tc("TC_7.4.1")
    async def test_situation_values_from_the_engine(self, tc):
        result = CashFlowResult(
            projection("780.00", "480.00", "Sostenibile"),
            D("300.00"),
            [DENTIST, REFUND],
            [SALARY, RENT, GOAL, GYM],
        )
        reader = FakeReader([SALARY])
        cashflow = FakeCashFlow(result)
        dao, data = adapter(reader, cashflow)

        situation = await data.situation(7, TODAY)

        assert dao.reads == 1
        assert cashflow.calls == [(7, TODAY, reader)]
        assert situation.as_of == TODAY
        assert situation.balance_today == D("1450.00")
        assert situation.projection == ProjectionSummary(
            D("780.00"), CRITICAL, D("480.00"), "Sostenibile"
        )
        assert situation.daily_safe_to_spend == D("12.97")
        assert situation.safety_buffer == D("300.00")
        assert situation.horizon_end_date == HORIZON_END
        assert situation.next_income_date == NEXT_INCOME
        # Dentista 150 + affitto 600 (5/12) + accantonamento 100 (25/11); palestra di oggi già
        # registrata, la prossima oltre l'orizzonte; stipendio e rimborso sono entrate.
        assert situation.upcoming_outflows_total == D("850.00")

    @tc("TC_7.4.2")
    async def test_situation_without_income_rules(self, tc):
        result = CashFlowResult(projection("780.00", "480.00", "Sostenibile"), D("300.00"), [], [])
        _, data = adapter(FakeReader([]), FakeCashFlow(result))

        situation = await data.situation(7, TODAY)

        assert situation.next_income_date is None
        assert situation.upcoming_outflows_total == D("0.00")

    @tc("TC_7.4.3")
    async def test_situation_projection_not_available(self, tc):
        _, data = adapter(FakeReader([]), FakeCashFlow(error=SETUP_MISSING))

        with pytest.raises(ConflictError, match="saldo iniziale"):
            await data.situation(7, TODAY)

    @tc("TC_7.4.4")
    async def test_simulate_expense_without_and_with_the_expense(self, tc):
        before = projection("780.00", "480.00", "Sostenibile")
        after = projection("180.00", "0.00", "Attenzione")
        reader = FakeReader([SALARY])
        simulator = FakeSimulator(before, after)
        dao, data = adapter(reader, simulator=simulator)

        simulation = await data.simulate_expense(7, TODAY, D("600.00"), TODAY)

        scenario = HypotheticalExpense(expense_date=TODAY, amount=D("600.00"))
        assert dao.reads == 1
        assert simulator.calls == [(7, TODAY, None, reader), (7, TODAY, scenario, reader)]
        assert simulator.discarded == [scenario]
        assert (simulation.amount, simulation.expense_date) == (D("600.00"), TODAY)
        assert simulation.before.minimum_balance == D("780.00")
        assert simulation.after == ProjectionSummary(D("180.00"), CRITICAL, D("0.00"), "Attenzione")
        assert simulation.safety_buffer == D("300.00")
        assert simulation.buffer_shortfall == D("120.00")
        assert simulation.next_income_date == NEXT_INCOME

    @tc("TC_7.4.5")
    async def test_simulate_expense_rejected_by_the_engine(self, tc):
        error = ValueError("La data della spesa ipotetica deve rientrare nell'orizzonte.")
        _, data = adapter(FakeReader([]), simulator=FakeSimulator(error=error))

        with pytest.raises(ValueError, match="orizzonte"):
            await data.simulate_expense(7, TODAY, D("600.00"), date(2027, 6, 1))

    @tc("TC_7.4.6")
    async def test_simulate_expense_without_setup(self, tc):
        simulator = FakeSimulator(error=ConflictError(SETUP_MISSING))
        _, data = adapter(FakeReader([]), simulator=simulator)

        with pytest.raises(ConflictError):
            await data.simulate_expense(7, TODAY, D("600.00"), TODAY)

    @tc("TC_7.4.7")
    async def test_compare_alternatives_without_the_simulator(self, tc):
        dao, data = adapter(FakeReader([]))

        with pytest.raises(FinancialDataUnavailableError):
            await data.compare_alternatives(7, TODAY, AlternativesRequest(D("600.00")))
        assert dao.reads == 0

    @tc("TC_7.4.8")
    async def test_compare_alternatives_postponed_to_next_income(self, tc):
        simulator = StubAlternativeSimulator(
            [
                option("immediate", TODAY, "180.00", "600.00"),
                option("postponed", NEXT_INCOME, "540.00", "600.00"),
            ]
        )

        result = await engine(simulator).compare_alternatives(
            7, TODAY, AlternativesRequest(amount=D("600.00"))
        )

        ((id_user, data, today, check_category),) = simulator.calls
        assert (id_user, today, check_category) == (7, TODAY, False)
        assert data.amount == D("600.00")
        assert data.expense_date == TODAY
        assert data.postponed_date is None and data.postpone_to_next_income is True
        assert data.installments is None and data.taeg is None
        assert result.amount == D("600.00")
        assert [(o.mode, o.purchase_date) for o in result.outcomes] == [
            ("immediate", TODAY),
            ("postponed", NEXT_INCOME),
        ]
        assert result.outcomes[1].projection == ProjectionSummary(
            D("540.00"), CRITICAL, D("0.00"), "Attenzione"
        )
        assert result.highest_minimum_mode == "postponed"

    @tc("TC_7.4.9")
    async def test_compare_alternatives_date_and_installments(self, tc):
        postponed = date(2026, 12, 5)
        simulator = StubAlternativeSimulator(
            [
                option("immediate", TODAY, "180.00", "600.00"),
                option("postponed", postponed, "500.00", "600.00"),
                option(
                    "installments",
                    TODAY,
                    "700.00",
                    "619.92",
                    installments=12,
                    installment_amount=D("51.66"),
                    taeg=D("5.90"),
                ),
            ]
        )
        request = AlternativesRequest(D("600.00"), postponed, 12, D("5.90"))

        result = await engine(simulator).compare_alternatives(7, TODAY, request)

        data = simulator.calls[0][1]
        assert data.postponed_date == postponed and data.postpone_to_next_income is False
        assert (data.installments, data.taeg) == (12, D("5.90"))
        rates = result.outcomes[2]
        assert (rates.installments, rates.monthly_installment, rates.taeg) == (
            12,
            D("51.66"),
            D("5.90"),
        )
        assert rates.total_cost == D("619.92")
        assert result.highest_minimum_mode == "installments"

    @tc("TC_7.4.10")
    async def test_compare_alternatives_engine_error(self, tc):
        error = ConflictError("Inserisci il saldo iniziale per avviare la simulazione")
        simulator = StubAlternativeSimulator(error=error)

        with pytest.raises(ConflictError) as exc:
            await engine(simulator).compare_alternatives(
                7, TODAY, AlternativesRequest(amount=D("600.00"))
            )
        assert exc.value is error
