"""Unit testing e Category Partition di value_check.unverified_values (TCS, SS7, TC_7.3.x)
UC_RF_PRE_5 - SS7 (RNF_AF_7, RNF_AF_5)

Ogni caso è identificato dal Test Case ID della Test Case Specification; categorie, scelte,
vincoli e test frame sono nel Test Plan (Unit Test Cases → SS7 → value_check).
Altri test dei formati (giorno o mese da soli, anno a due cifre, segno meno, valori booleani):
tests/assistant/test_value_check.py.
"""

import pytest

from app.service.assistant.value_check import AllowedValues, unverified_values

# Risultati delle funzioni di SC_RF_PRE_5 e di un confronto a rate.
RESULTS = AllowedValues(
    [
        {
            "expense_amount": "600.00",
            "with_expense": {"minimum_balance": "180.00", "critical_date": "2026-11-30"},
            "safety_buffer": "300.00",
            "buffer_shortfall": "120.00",
            "next_income_date": "2026-12-27",
            "modes": [{"total_cost": "1234.50", "taeg": "5.90"}],
        }
    ]
)
NO_RESULTS = AllowedValues([])


def tc(code: str):
    return pytest.mark.parametrize("tc", [pytest.param(None, id=code)])


class TestValueCheck:
    """Test Driver per unverified_values."""

    @tc("TC_7.3.1")
    def test_unverified_values_all_in_the_results(self, tc):
        answer = (
            "Il Saldo Minimo sarebbe 180,00 € il 30/11/2026 (2026-11-30); con TAEG 5,9% il costo "
            "totale è 1.234,50 €."
        )

        assert unverified_values(answer, RESULTS) == []

    @tc("TC_7.3.2")
    def test_unverified_values_value_not_in_the_results(self, tc):
        assert unverified_values("Ti resterebbero 420 € disponibili.", RESULTS) == ["420"]

    @tc("TC_7.3.3")
    def test_unverified_values_impossible_date(self, tc):
        assert unverified_values("Il 31/02/2026 non esiste.", RESULTS) == ["31/02/2026"]

    @tc("TC_7.3.4")
    def test_unverified_values_without_results(self, tc):
        assert unverified_values("Il tuo STS è 50 €.", NO_RESULTS) == ["50"]

    @tc("TC_7.3.5")
    def test_unverified_values_text_without_numbers(self, tc):
        assert unverified_values("Di quale importo parliamo?", NO_RESULTS) == []
