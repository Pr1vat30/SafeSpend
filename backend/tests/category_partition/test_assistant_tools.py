"""Unit testing e Category Partition di AssistantTools.run (TCS, SS7, TC_7.2.x)
UC_RF_PRE_5 - SS7 (RF_PRE_5, RF_PRE_2, RF_PRE_3, RNF_PV_1)

Ogni caso è identificato dal Test Case ID della Test Case Specification; categorie, scelte,
vincoli e test frame sono nel Test Plan (Unit Test Cases → SS7 → AssistantTools). FinancialData
è sostituita dallo stub ScenarioData (valori di SC_RF_PRE_5) o UnavailableData.
Altri test delle funzioni (valori limite di importo, rate e TAEG): tests/assistant/test_tools.py.
"""

from datetime import date
from decimal import Decimal

import pytest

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


async def run(name: str, data=None, **args):
    return await AssistantTools(data or ScenarioData(), USER, TODAY).run(FunctionCall(name, args))


def tc(code: str):
    return pytest.mark.parametrize("tc", [pytest.param(None, id=code)])


class TestAssistantTools:
    """Test Driver per AssistantTools.run."""

    @tc("TC_7.2.1")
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

    @tc("TC_7.2.2")
    async def test_run_simulation_today(self, tc):
        data = ScenarioData()

        result = await run(SIMULATE_EXPENSE, data, amount=600)

        assert data.calls == [("simulate", USER, TODAY, Decimal("600.00"), TODAY)]
        assert result.payload["with_expense"] == {
            "minimum_balance": "180.00",
            "critical_date": "2026-11-30",
            "safe_to_spend": "0.00",
            "risk_level": "Attenzione",
        }
        assert result.payload["without_expense"]["minimum_balance"] == "780.00"
        assert result.payload["buffer_shortfall"] == "120.00"
        assert result.payload["next_income_date"] == "2026-12-27"
        shown = {v.label: v.value for v in result.display}
        assert shown["Saldo Minimo (con la spesa)"] == "180,00 €"

    @tc("TC_7.2.3")
    async def test_run_simulation_on_a_date(self, tc):
        data = ScenarioData()

        result = await run(SIMULATE_EXPENSE, data, amount=600, expense_date="2026-12-01")

        assert data.calls[0][4] == date(2026, 12, 1)
        assert result.payload["expense_date"] == "2026-12-01"

    @tc("TC_7.2.4")
    async def test_run_amount_not_valid(self, tc):
        data = ScenarioData()

        result = await run(SIMULATE_EXPENSE, data, amount=0)

        assert result.payload == {"error": msg.AMOUNT_INVALID}
        assert result.display == ()
        assert data.calls == []

    @tc("TC_7.2.5")
    async def test_run_date_in_another_format(self, tc):
        data = ScenarioData()

        result = await run(SIMULATE_EXPENSE, data, amount=600, expense_date="30/11/2026")

        assert result.payload == {"error": msg.DATE_INVALID}
        assert data.calls == []

    @tc("TC_7.2.6")
    async def test_run_alternatives_without_installments(self, tc):
        data = ScenarioData()

        result = await run(COMPARE_ALTERNATIVES, data, amount=600)

        assert data.calls[0][3] == AlternativesRequest(Decimal("600.00"))
        assert [m["mode"] for m in result.payload["modes"]] == ["immediate", "postponed"]
        assert result.payload["highest_minimum_mode"] == "posticipata"

    @tc("TC_7.2.7")
    async def test_run_alternatives_with_installments(self, tc):
        data = ScenarioData()

        result = await run(COMPARE_ALTERNATIVES, data, amount=600, installments=12, taeg="5.9")

        request = data.calls[0][3]
        assert (request.installments, request.taeg) == (12, Decimal("5.9"))
        mode = result.payload["modes"][-1]
        assert (mode["mode"], mode["installments"], Decimal(mode["taeg"])) == (
            "installments",
            12,
            Decimal("5.9"),
        )
        assert result.payload["highest_minimum_mode"] == "a rate"

    @tc("TC_7.2.8")
    async def test_run_installments_not_valid(self, tc):
        data = ScenarioData()

        result = await run(COMPARE_ALTERNATIVES, data, amount=600, installments=25, taeg=5)

        assert result.payload == {"error": msg.INSTALLMENTS_INVALID}
        assert data.calls == []

    @tc("TC_7.2.9")
    async def test_run_unknown_function(self, tc):
        result = await run("delete_everything")

        assert result.payload == {"error": msg.TOOL_UNKNOWN}

    @tc("TC_7.2.10")
    async def test_run_engine_not_available(self, tc):
        result = await run(SIMULATE_EXPENSE, UnavailableData(), amount=600)

        assert result.payload == {"error": msg.TOOL_DATA_UNAVAILABLE}
