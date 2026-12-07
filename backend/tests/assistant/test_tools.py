"""Functions exposed to the model (RF_PRE_5, RNF_PV_1, RF_PRE_2, RF_PRE_3).

Category Partition specification (RNF_OP_1) of `AssistantTools.run(call)`:

Parameters
  function name   known [property Known] | unknown [error]
  amount          missing [error] | not a number [error] | boolean [error] | <= 0 [error]
                  | 0.01 = minimum [property AmountOk] | normal 600 [property AmountOk]
                  | 1 000 000 000 = maximum [property AmountOk] | above maximum [error]
                  | more than 2 decimals [error]
  expense_date    missing → today [if AmountOk] | ISO date [if AmountOk] | other format [error]
  installments    missing [property NoInstalments] | 2 = minimum | 24 = maximum | 1 [error]
                  | 25 [error] | not an integer [error]
  taeg            missing [if NoInstalments] | 0 = minimum | 100 = maximum | -1 [error]
                  | 101 [error] | only one of installments/taeg [error]
Environment
  engine          available | not available yet [single] | rejects the arguments [single]

Test frames (id → test): see the `ids` of each parametrized test and the TF numbers below.
Further frames: TF30 amount not finite ("Infinity") [error], TF31 decimal comma ("600,50"),
TF32 empty expense_date → today.

The test cases of the TCS (TC_7.2.x, derived from the Category Partition of the Test Plan) are in
tests/category_partition/test_assistant_tools.py.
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


def tools(data=None) -> AssistantTools:
    return AssistantTools(data or ScenarioData(), USER, TODAY)


async def run(name: str, data=None, **args):
    return await tools(data).run(FunctionCall(name, args))


# --- simulate_expense (RF_PRE_2) --------------------------------------------------------------


async def test_tf01_simulation_returns_the_values_of_sc_rf_pre_5():
    """TF01: known, amount normal, date missing → today, engine available."""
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
    [("0.01", Decimal("0.01")), ("1000000000", Decimal("1000000000.00")), (99.9, Decimal("99.90"))],
    ids=["TF02-minimum", "TF03-maximum", "TF04-float"],
)
async def test_valid_amounts_reach_the_engine(amount, expected):
    data = ScenarioData()
    await run(SIMULATE_EXPENSE, data, amount=amount, expense_date="2026-12-01")
    assert data.calls[0][3:] == (expected, date(2026, 12, 1))  # TF05: ISO date passed as is


@pytest.mark.parametrize(
    "args",
    [
        {},
        {"amount": "dieci"},
        {"amount": True},
        {"amount": 0},
        {"amount": -5},
        {"amount": "1000000000.01"},
        {"amount": "12.345"},
    ],
    ids=[
        "TF06-missing",
        "TF07-not-a-number",
        "TF08-bool",
        "TF09-zero",
        "TF10-negative",
        "TF11-above-max",
        "TF12-decimals",
    ],
)
async def test_invalid_amount_is_returned_to_the_model(args):
    result = await run(SIMULATE_EXPENSE, **args)
    assert result.payload == {"error": msg.AMOUNT_INVALID}
    assert result.display == ()


async def test_tf13_date_in_another_format_is_returned_to_the_model():
    result = await run(SIMULATE_EXPENSE, amount=10, expense_date="30/11/2026")
    assert result.payload == {"error": msg.DATE_INVALID}


# --- get_financial_situation (RF_CF_4) --------------------------------------------------------


async def test_tf14_situation_sends_only_aggregated_values():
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


# --- compare_purchase_alternatives (RF_PRE_3) -------------------------------------------------


async def test_tf15_alternatives_without_instalments():
    data = ScenarioData()
    result = await run(COMPARE_ALTERNATIVES, data, amount=600)

    assert data.calls[0][3] == AlternativesRequest(Decimal("600.00"))
    assert [m["mode"] for m in result.payload["modes"]] == ["immediate", "postponed"]
    assert result.payload["highest_minimum_mode"] == "posticipata"


@pytest.mark.parametrize(
    ("installments", "taeg"),
    [(2, 0), (24, 100), (12.0, "5.9")],
    ids=["TF16-minimum", "TF17-maximum", "TF18-normal"],
)
async def test_instalments_and_taeg_are_passed_and_echoed(installments, taeg):
    data = ScenarioData()
    result = await run(COMPARE_ALTERNATIVES, data, amount=600, installments=installments, taeg=taeg)

    request = data.calls[0][3]
    assert (request.installments, request.taeg) == (int(installments), Decimal(str(taeg)))
    mode = result.payload["modes"][-1]
    # Echoed so that "12 rate al 5,9%" passes the value check (RNF_AF_7).
    assert (mode["mode"], mode["installments"]) == ("installments", int(installments))
    assert Decimal(mode["taeg"]) == Decimal(str(taeg))
    assert result.payload["highest_minimum_mode"] == "a rate"


@pytest.mark.parametrize(
    ("args", "error"),
    [
        ({"installments": 1, "taeg": 5}, msg.INSTALLMENTS_INVALID),
        ({"installments": 25, "taeg": 5}, msg.INSTALLMENTS_INVALID),
        ({"installments": 2.5, "taeg": 5}, msg.INSTALLMENTS_INVALID),
        ({"installments": 12, "taeg": -1}, msg.TAEG_INVALID),
        ({"installments": 12, "taeg": 101}, msg.TAEG_INVALID),
        ({"installments": 12}, msg.INSTALLMENTS_NEED_TAEG),
        ({"taeg": 5}, msg.INSTALLMENTS_NEED_TAEG),
    ],
    ids=[
        "TF19-one",
        "TF20-25",
        "TF21-not-int",
        "TF22-taeg-neg",
        "TF23-taeg-101",
        "TF24-no-taeg",
        "TF25-no-installments",
    ],
)
async def test_invalid_alternative_options(args, error):
    result = await run(COMPARE_ALTERNATIVES, amount=100, **args)
    assert result.payload == {"error": error}


# --- function name and engine (environment) ---------------------------------------------------


async def test_tf26_unknown_function():
    assert (await run("delete_everything")).payload == {"error": msg.TOOL_UNKNOWN}


@pytest.mark.parametrize("name", [GET_SITUATION, SIMULATE_EXPENSE, COMPARE_ALTERNATIVES])
async def test_tf27_engine_not_available_yet(name):
    result = await run(name, UnavailableData(), amount=10)
    assert result.payload == {"error": msg.TOOL_DATA_UNAVAILABLE}


class RejectingData(ScenarioData):
    async def simulate_expense(self, *args):
        raise ValueError("La data della spesa ipotetica deve rientrare nell'orizzonte.")

    async def situation(self, *args):
        raise ConflictError("Inserisci il saldo iniziale per calcolare la proiezione.")


async def test_tf28_engine_errors_are_returned_to_the_model():
    assert (await run(SIMULATE_EXPENSE, RejectingData(), amount=10)).payload == {
        "error": "La data della spesa ipotetica deve rientrare nell'orizzonte."
    }
    assert (await run(GET_SITUATION, RejectingData())).payload == {
        "error": "Inserisci il saldo iniziale per calcolare la proiezione."
    }


async def test_tf29_current_situation_only_when_the_engine_answers():
    assert await tools(UnavailableData()).current_situation() is None
    assert (await tools().current_situation()).payload["risk_level"] == "Sostenibile"


async def test_tf30_amount_not_finite_is_returned_to_the_model():
    data = ScenarioData()
    result = await run(SIMULATE_EXPENSE, data, amount="Infinity")

    assert result.payload == {"error": msg.AMOUNT_INVALID}
    assert data.calls == []


async def test_tf31_amount_with_a_decimal_comma():
    data = ScenarioData()
    await run(SIMULATE_EXPENSE, data, amount="600,50", expense_date="2026-12-01")

    assert data.calls[0][3:] == (Decimal("600.50"), date(2026, 12, 1))


async def test_tf32_empty_date_means_today():
    data = ScenarioData()
    await run(SIMULATE_EXPENSE, data, amount=600, expense_date="")

    assert data.calls[0][4] == TODAY
