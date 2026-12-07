"""Unit testing e Category Partition per AssistantTools.run
UC_RF_PRE_5 - SS7 (RF_PRE_5, RF_PRE_2, RF_PRE_3, RNF_PV_1)

FinancialData è sostituita dallo stub ScenarioData (valori di SC_RF_PRE_5) o UnavailableData.
TF01-TF29 riprendono i test di tests/assistant/test_tools.py (in main); TF30-TF32 sono i frame
aggiunti.

Categorie
  nome funzione  nota [property Known] | sconosciuta [error]
  amount         assente [error] | non numerico [error] | booleano [error] | <= 0 [error]
                 | 0,01 minimo | 600 normale | 1 000 000 000 massimo | oltre il massimo [error]
                 | più di 2 decimali [error] | non finito: NaN, Infinity [error]
                 | stringa con virgola decimale
  expense_date   assente o vuota (oggi) | data ISO | altro formato [error]
  installments   assente | 2 minimo | 24 massimo | 1 [error] | 25 [error] | non intero [error]
  taeg           assente | 0 minimo | 100 massimo | -1 [error] | 101 [error]
                 | solo uno tra installments e taeg [error]
  motore         disponibile | non ancora disponibile [single] | rifiuta gli argomenti [single]

Test frame
  simulate_expense
    TF01 importo 600, data assente (oggi): valori di SC_RF_PRE_5
    TF02 importo minimo 0,01   TF03 importo massimo   TF04 importo float
    TF05 data ISO passata al motore così com'è
    TF06-TF12 importo assente, non numerico, booleano, zero, negativo, oltre il massimo,
              tre decimali [error]
    TF13 data in altro formato [error]
  get_financial_situation
    TF14 solo valori aggregati (RNF_PV_1)
  compare_purchase_alternatives
    TF15 senza rate   TF16 2 rate, TAEG 0   TF17 24 rate, TAEG 100   TF18 12 rate, TAEG 5,9
    TF19-TF25 rate 1, 25, non intere; TAEG -1, 101; solo rate; solo TAEG [error]
  nome e motore
    TF26 funzione sconosciuta [error]       TF27 motore non ancora disponibile [single]
    TF28 errori del motore restituiti al modello [single]
    TF29 situazione attuale solo se il motore risponde
  frame aggiunti
    TF30 importo "Infinity" [error] (rappresenta la scelta "non finito", come NaN)
    TF31 importo "600,50": accettato come 600.50
    TF32 expense_date "": spesa simulata oggi

ID provvisori TC_7.2.<TF>: da allineare alla numerazione del TCS.
"""

from datetime import date
from decimal import Decimal

import pytest

from app.core.exceptions import ConflictError
from app.service.assistant import messages as msg
from app.service.assistant.financial_data import AlternativesRequest
from app.service.assistant.llm import FunctionCall
from app.service.assistant.tools import (
    COMPARE_ALTERNATIVES,
    GET_SITUATION,
    SIMULATE_EXPENSE,
    AssistantTools,
)
from tests.assistant.fakes import TODAY, ScenarioData, UnavailableData

USER = 7
ISO_DATE = "2026-12-01"


def tools(data=None) -> AssistantTools:
    return AssistantTools(data or ScenarioData(), USER, TODAY)


async def run(name: str, data=None, **args):
    return await tools(data).run(FunctionCall(name, args))


def tc(code: str):
    return pytest.mark.parametrize("tc", [pytest.param(None, id=code)])


class RejectingData(ScenarioData):
    async def simulate_expense(self, *args):
        raise ValueError("La data della spesa ipotetica deve rientrare nell'orizzonte.")

    async def situation(self, *args):
        raise ConflictError("Inserisci il saldo iniziale per calcolare la proiezione.")


class TestAssistantTools:
    """Test Driver per AssistantTools.run (e current_situation)."""

    @tc("TC_7.2.1")
    async def test_run_simulation_values_of_sc_rf_pre_5(self, tc):
        data = ScenarioData()

        result = await run(SIMULATE_EXPENSE, data, amount=600)

        assert data.calls == [("simulate", USER, TODAY, Decimal("600.00"), TODAY)]
        assert result.payload == {
            "expense_amount": "600.00",
            "expense_date": "2026-11-20",
            "without_expense": {
                "minimum_balance": "780.00",
                "critical_date": "2026-11-30",
                "safe_to_spend": "480.00",
                "risk_level": "Sostenibile",
            },
            "with_expense": {
                "minimum_balance": "180.00",
                "critical_date": "2026-11-30",
                "safe_to_spend": "0.00",
                "risk_level": "Attenzione",
            },
            "safety_buffer": "300.00",
            "buffer_shortfall": "120.00",
            "next_income_date": "2026-12-27",
        }
        shown = {v.label: v.value for v in result.display}
        assert shown["Saldo Minimo (con la spesa)"] == "180,00 €"
        assert shown["Quota del Safety Buffer intaccata"] == "120,00 €"
        assert shown["Prossima entrata"] == "27/12/2026"

    @pytest.mark.parametrize(
        ("amount", "expected"),
        [
            pytest.param("0.01", Decimal("0.01"), id="TC_7.2.2"),
            pytest.param("1000000000", Decimal("1000000000.00"), id="TC_7.2.3"),
            pytest.param(99.9, Decimal("99.90"), id="TC_7.2.4"),
        ],
    )
    async def test_run_valid_amount(self, amount, expected):
        data = ScenarioData()

        await run(SIMULATE_EXPENSE, data, amount=amount, expense_date=ISO_DATE)

        assert data.calls[0][3] == expected

    @tc("TC_7.2.5")
    async def test_run_iso_date(self, tc):
        data = ScenarioData()

        result = await run(SIMULATE_EXPENSE, data, amount=600, expense_date=ISO_DATE)

        assert data.calls[0][4] == date(2026, 12, 1)
        assert result.payload["expense_date"] == ISO_DATE

    @pytest.mark.parametrize(
        "args",
        [
            pytest.param({}, id="TC_7.2.6"),
            pytest.param({"amount": "dieci"}, id="TC_7.2.7"),
            pytest.param({"amount": True}, id="TC_7.2.8"),
            pytest.param({"amount": 0}, id="TC_7.2.9"),
            pytest.param({"amount": -5}, id="TC_7.2.10"),
            pytest.param({"amount": "1000000000.01"}, id="TC_7.2.11"),
            pytest.param({"amount": "12.345"}, id="TC_7.2.12"),
            pytest.param({"amount": "Infinity"}, id="TC_7.2.30"),
        ],
    )
    async def test_run_amount_not_valid(self, args):
        data = ScenarioData()

        result = await run(SIMULATE_EXPENSE, data, **args)

        assert result.payload == {"error": msg.AMOUNT_INVALID}
        assert result.display == ()
        assert data.calls == []

    @tc("TC_7.2.13")
    async def test_run_date_in_another_format(self, tc):
        result = await run(SIMULATE_EXPENSE, amount=10, expense_date="30/11/2026")

        assert result.payload == {"error": msg.DATE_INVALID}

    @tc("TC_7.2.14")
    async def test_run_situation_only_aggregated_values(self, tc):
        result = await run(GET_SITUATION)

        assert set(result.payload) == {
            "as_of",
            "horizon_end_date",
            "balance_today",
            "minimum_balance",
            "critical_date",
            "safe_to_spend",
            "risk_level",
            "daily_safe_to_spend",
            "safety_buffer",
            "buffer_shortfall",
            "next_income_date",
            "upcoming_outflows_total",
        }
        assert result.payload["buffer_shortfall"] == "0.00"

    @tc("TC_7.2.15")
    async def test_run_alternatives_without_installments(self, tc):
        data = ScenarioData()

        result = await run(COMPARE_ALTERNATIVES, data, amount=600)

        assert data.calls[0][3] == AlternativesRequest(Decimal("600.00"))
        assert [m["mode"] for m in result.payload["modes"]] == ["immediate", "postponed"]
        assert result.payload["highest_minimum_mode"] == "posticipata"

    @pytest.mark.parametrize(
        ("installments", "taeg"),
        [
            pytest.param(2, 0, id="TC_7.2.16"),
            pytest.param(24, 100, id="TC_7.2.17"),
            pytest.param(12.0, "5.9", id="TC_7.2.18"),
        ],
    )
    async def test_run_alternatives_with_installments(self, installments, taeg):
        data = ScenarioData()

        result = await run(
            COMPARE_ALTERNATIVES, data, amount=600, installments=installments, taeg=taeg
        )

        request = data.calls[0][3]
        assert (request.installments, request.taeg) == (int(installments), Decimal(str(taeg)))
        mode = result.payload["modes"][-1]
        assert (mode["mode"], mode["installments"]) == ("installments", int(installments))
        assert Decimal(mode["taeg"]) == Decimal(str(taeg))
        assert result.payload["highest_minimum_mode"] == "a rate"

    @pytest.mark.parametrize(
        ("args", "error"),
        [
            pytest.param({"installments": 1, "taeg": 5}, msg.INSTALLMENTS_INVALID, id="TC_7.2.19"),
            pytest.param({"installments": 25, "taeg": 5}, msg.INSTALLMENTS_INVALID, id="TC_7.2.20"),
            pytest.param(
                {"installments": 2.5, "taeg": 5}, msg.INSTALLMENTS_INVALID, id="TC_7.2.21"
            ),
            pytest.param({"installments": 12, "taeg": -1}, msg.TAEG_INVALID, id="TC_7.2.22"),
            pytest.param({"installments": 12, "taeg": 101}, msg.TAEG_INVALID, id="TC_7.2.23"),
            pytest.param({"installments": 12}, msg.INSTALLMENTS_NEED_TAEG, id="TC_7.2.24"),
            pytest.param({"taeg": 5}, msg.INSTALLMENTS_NEED_TAEG, id="TC_7.2.25"),
        ],
    )
    async def test_run_alternatives_options_not_valid(self, args, error):
        data = ScenarioData()

        result = await run(COMPARE_ALTERNATIVES, data, amount=100, **args)

        assert result.payload == {"error": error}
        assert data.calls == []

    @tc("TC_7.2.26")
    async def test_run_unknown_function(self, tc):
        result = await run("delete_everything")

        assert result.payload == {"error": msg.TOOL_UNKNOWN}

    @tc("TC_7.2.27")
    async def test_run_engine_not_available(self, tc):
        for name in (GET_SITUATION, SIMULATE_EXPENSE, COMPARE_ALTERNATIVES):
            result = await run(name, UnavailableData(), amount=10)

            assert result.payload == {"error": msg.TOOL_DATA_UNAVAILABLE}

    @tc("TC_7.2.28")
    async def test_run_engine_errors_returned_to_the_model(self, tc):
        simulation = await run(SIMULATE_EXPENSE, RejectingData(), amount=10)
        situation = await run(GET_SITUATION, RejectingData())

        assert simulation.payload == {
            "error": "La data della spesa ipotetica deve rientrare nell'orizzonte."
        }
        assert situation.payload == {
            "error": "Inserisci il saldo iniziale per calcolare la proiezione."
        }

    @tc("TC_7.2.29")
    async def test_current_situation_only_when_the_engine_answers(self, tc):
        assert await tools(UnavailableData()).current_situation() is None
        assert (await tools().current_situation()).payload["risk_level"] == "Sostenibile"

    @tc("TC_7.2.31")
    async def test_run_amount_with_decimal_comma(self, tc):
        data = ScenarioData()

        result = await run(SIMULATE_EXPENSE, data, amount="600,50", expense_date=ISO_DATE)

        assert data.calls == [("simulate", USER, TODAY, Decimal("600.50"), date(2026, 12, 1))]
        assert result.payload["expense_amount"] == "600.50"

    @tc("TC_7.2.32")
    async def test_run_empty_date_means_today(self, tc):
        data = ScenarioData()

        result = await run(SIMULATE_EXPENSE, data, amount=600, expense_date="")

        assert data.calls == [("simulate", USER, TODAY, Decimal("600.00"), TODAY)]
        assert result.payload["expense_date"] == TODAY.isoformat()
