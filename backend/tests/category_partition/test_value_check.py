"""Unit testing e Category Partition per value_check.unverified_values
UC_RF_PRE_5 - SS7 (RNF_AF_7)

Specifica Category Partition completa nel docstring di tests/assistant/test_value_check.py
(TF01-TF04, test in main). Frame aggiunti:

Categorie aggiunte
  valore nei risultati   booleano (non è un numero) | data ISO inesistente (non è una data)
  formato nel testo      data con anno inesistente [error] | anno a due cifre
                         | importo con segno meno

Test frame
  TF05 risultato booleano True: "1" nel testo non è verificato
  TF06 risultato "2026-02-30": non è una data, il 30/02/2026 nel testo non è verificato
  TF07 testo con data inesistente "31/02/2026" [error]: segnalata
  TF08 testo con anno a due cifre "30/11/26": verificata
  TF09 testo con "-180,00 €" e 180.00 nei risultati: verificato (il segno è ignorato)

ID provvisori TC_7.3.<TF>: da allineare alla numerazione del TCS.
"""

import pytest

from app.service.assistant.value_check import AllowedValues, unverified_values

ALLOWED = AllowedValues([{"minimum_balance": "180.00", "critical_date": "2026-11-30"}])


class TestValueCheck:
    """Test Driver per unverified_values."""

    @pytest.mark.parametrize("tc", [pytest.param(None, id="TC_7.3.5")])
    def test_unverified_values_boolean_is_not_a_number(self, tc):
        allowed = AllowedValues([{"postpone_to_next_income": True}])

        assert unverified_values("Ti resta 1 €.", allowed) == ["1"]

    @pytest.mark.parametrize("tc", [pytest.param(None, id="TC_7.3.6")])
    def test_unverified_values_impossible_date_in_the_results(self, tc):
        allowed = AllowedValues([{"critical_date": "2026-02-30"}])

        assert allowed.dates == set()
        assert unverified_values("Il 30/02/2026.", allowed) == ["30/02/2026"]

    @pytest.mark.parametrize("tc", [pytest.param(None, id="TC_7.3.7")])
    def test_unverified_values_impossible_date_with_year(self, tc):
        assert unverified_values("Il 31/02/2026 non esiste.", ALLOWED) == ["31/02/2026"]

    @pytest.mark.parametrize("tc", [pytest.param(None, id="TC_7.3.8")])
    def test_unverified_values_two_digit_year(self, tc):
        assert unverified_values("La Data Critica è il 30/11/26.", ALLOWED) == []

    @pytest.mark.parametrize("tc", [pytest.param(None, id="TC_7.3.9")])
    def test_unverified_values_negative_amount(self, tc):
        assert unverified_values("Il saldo sarebbe -180,00 €.", ALLOWED) == []
