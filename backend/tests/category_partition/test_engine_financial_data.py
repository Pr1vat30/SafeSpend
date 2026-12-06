"""Unit testing e Category Partition per EngineFinancialData.compare_alternatives
UC_RF_PRE_5 - SS7 (RF_PRE_3 tramite l'assistente, RNF_AF_1)

L'AlternativeSimulator di SS6 è sostituito da uno stub che registra la richiesta ricevuta e
restituisce le opzioni preparate dal test. In main (tests/assistant/test_engine_data.py, TF07) è
testato solo il caso senza simulatore.

Categorie
  simulatore        configurato | assente [error] (TF07, in main)
  postponed_date    assente (posticipo alla prossima entrata) | data indicata
  rate              assenti | 12 rate con TAEG
  esito motore      opzioni calcolate | ConflictError (saldo iniziale mancante) [error]

Test frame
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
from app.service.assistant.financial_data import AlternativesRequest, ProjectionSummary

TODAY = date(2026, 11, 20)
NEXT_INCOME = date(2026, 11, 27)
CRITICAL = date(2026, 11, 30)
D = Decimal


def option(mode, payment_date, minimum, total, **extra):
    """Opzione come PaymentOptionRead: solo i campi letti da EngineFinancialData."""
    projection = SimpleNamespace(
        minimum_balance=D(minimum),
        critical_date=CRITICAL,
        safe_to_spend=D("0.00"),
        risk_level="Attenzione",
    )
    values = {"installments": None, "installment_amount": None, "taeg": None}
    return SimpleNamespace(
        mode=mode,
        payment_date=payment_date,
        projection=projection,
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


class TestEngineFinancialData:
    """Test Driver per EngineFinancialData.compare_alternatives."""

    @pytest.mark.parametrize("tc", [pytest.param(None, id="TC_7.4.8")])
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

    @pytest.mark.parametrize("tc", [pytest.param(None, id="TC_7.4.9")])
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

    @pytest.mark.parametrize("tc", [pytest.param(None, id="TC_7.4.10")])
    async def test_compare_alternatives_engine_error(self, tc):
        error = ConflictError("Inserisci il saldo iniziale per avviare la simulazione")
        simulator = StubAlternativeSimulator(error=error)

        with pytest.raises(ConflictError) as exc:
            await engine(simulator).compare_alternatives(
                7, TODAY, AlternativesRequest(amount=D("600.00"))
            )
        assert exc.value is error
