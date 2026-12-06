"""Unit testing e Category Partition per AssistantTools.run
UC_RF_PRE_5 - SS7 (RF_PRE_5, RNF_PV_1)

Specifica Category Partition completa nel docstring di tests/assistant/test_tools.py
(TF01-TF29, test in main). FinancialData è sostituita dallo stub ScenarioData. Frame aggiunti:

Categorie aggiunte
  amount         valore non finito: NaN, Infinity [error] (il testo non numerico è TF07)
                 | stringa con virgola decimale
  expense_date   stringa vuota (equivale ad assente)

Test frame
  TF30 importo "Infinity" [error] (rappresenta la scelta "non finito", come NaN): errore
       restituito al modello, motore non chiamato
  TF31 importo "600,50": accettato come 600.50
  TF32 expense_date "": spesa simulata oggi

ID provvisori TC_7.2.<TF>: da allineare alla numerazione del TCS.
"""

from datetime import date
from decimal import Decimal

import pytest

from app.service.assistant import messages as msg
from app.service.assistant.llm import FunctionCall
from app.service.assistant.tools import SIMULATE_EXPENSE, AssistantTools
from tests.assistant.fakes import TODAY, ScenarioData


async def simulate(data: ScenarioData, **args):
    return await AssistantTools(data, 7, TODAY).run(FunctionCall(SIMULATE_EXPENSE, args))


class TestAssistantTools:
    """Test Driver per AssistantTools.run (funzione simulate_expense)."""

    @pytest.mark.parametrize("tc", [pytest.param(None, id="TC_7.2.30")])
    async def test_run_amount_not_finite(self, tc):
        data = ScenarioData()

        result = await simulate(data, amount="Infinity")

        assert result.payload == {"error": msg.AMOUNT_INVALID}
        assert result.display == ()
        assert data.calls == []

    @pytest.mark.parametrize("tc", [pytest.param(None, id="TC_7.2.31")])
    async def test_run_amount_with_decimal_comma(self, tc):
        data = ScenarioData()

        result = await simulate(data, amount="600,50", expense_date="2026-12-01")

        assert data.calls == [("simulate", 7, TODAY, Decimal("600.50"), date(2026, 12, 1))]
        assert result.payload["expense_amount"] == "600.50"

    @pytest.mark.parametrize("tc", [pytest.param(None, id="TC_7.2.32")])
    async def test_run_empty_date_means_today(self, tc):
        data = ScenarioData()

        result = await simulate(data, amount=600, expense_date="")

        assert data.calls == [("simulate", 7, TODAY, Decimal("600.00"), TODAY)]
        assert result.payload["expense_date"] == TODAY.isoformat()
