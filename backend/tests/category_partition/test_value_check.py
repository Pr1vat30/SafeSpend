"""Unit testing e Category Partition per value_check.unverified_values
UC_RF_PRE_5 - SS7 (RNF_AF_7, RNF_AF_5)

TF01-TF04 riprendono i test di tests/assistant/test_value_check.py (in main); TF05-TF09 sono i
frame aggiunti.

Categorie (un valore numerico del testo)
  tipo                  importo | data | percentuale | giorno o anno di una data dei risultati
                        | nessuno [single]
  formato               importo: 600 | 180,00 | 1.234,50 | 180.00 | -50 | -180,00 €
                        data: gg/mm/aaaa | gg/mm | gg/mm/aa | aaaa-mm-gg | "27 dicembre 2026"
                        | "27 dicembre" | data inesistente 31/02 o 31/02/2026 [error]
  presenza              nei risultati [property Known] | non nei risultati [error]
  valore nei risultati  numero | booleano (non è un numero) | data ISO inesistente
  risultati             presenti | nessuno

Test frame
  TF01 ogni tipo e formato nei risultati [property Known]: nessun valore segnalato
  TF02 valori non nei risultati e data inesistente [error]: segnalati (un caso per parametro)
  TF03 nessun risultato: ogni numero è segnalato
  TF04 nessun numero [single]: niente da verificare
  TF05 risultato booleano True: "1" nel testo non è verificato
  TF06 risultato "2026-02-30": non è una data, il 30/02/2026 nel testo non è verificato
  TF07 testo con data inesistente "31/02/2026" [error]: segnalata
  TF08 testo con anno a due cifre "30/11/26": verificata
  TF09 testo con "-180,00 €" e 180.00 nei risultati: verificato (il segno è ignorato)

ID provvisori TC_7.3.<TF>: da allineare alla numerazione del TCS.
"""

import pytest

from app.service.assistant.value_check import AllowedValues, unverified_values

RESULTS = AllowedValues(
    [
        {
            "expense_amount": "600.00",
            "with_expense": {"minimum_balance": "180.00", "critical_date": "2026-11-30"},
            "safety_buffer": "300.00",
            "buffer_shortfall": "120.00",
            "next_income_date": "2026-12-27",
            "modes": [{"total_cost": "1234.50", "taeg": "5.90", "balance": "-50.00"}],
            "risk_level": "Attenzione",
            "installments": 12,
        }
    ]
)
ALLOWED = AllowedValues([{"minimum_balance": "180.00", "critical_date": "2026-11-30"}])
VERIFIED_TEXTS = [
    "Puoi comprare il computer da 600 €.",
    "Il Saldo Minimo sarebbe 180,00 € il 30/11/2026.",
    "Intaccheresti il Safety Buffer di 120 €.",
    "Con lo stipendio del 27 eviteresti il problema.",
    "La prossima entrata arriva il 27 dicembre.",
    "La prossima entrata arriva il 27 dicembre 2026, cioè il 27/12.",
    "Data critica: 2026-11-30.",
    "Costo totale 1.234,50 € con TAEG 5,9% in 12 rate.",
    "Il saldo andrebbe in negativo di 50 €.",
    "Il saldo minimo sarebbe 180.00 euro.",
    "Il livello di rischio è Attenzione.",
    "",
]
REPORTED = [
    ("Ti resterebbero 420 € disponibili.", ["420"]),  # calcolato dal modello
    ("Il Saldo Minimo sarebbe 180,50 €.", ["180,50"]),  # decimali alterati
    ("La Data Critica è il 29/11/2026.", ["29/11/2026"]),
    ("La Data Critica è il 29 novembre.", ["29 novembre"]),
    ("Il TAEG sarebbe il 6%.", ["6"]),
    ("Data critica: 2026-11-29.", ["2026-11-29"]),
    ("Il 31/02 non esiste.", ["31/02"]),
    ("Hai speso 1.500 € e ne restano 600.", ["1.500"]),
]


def tc(code: str):
    return pytest.mark.parametrize("tc", [pytest.param(None, id=code)])


class TestValueCheck:
    """Test Driver per unverified_values."""

    @tc("TC_7.3.1")
    def test_unverified_values_in_the_results(self, tc):
        for text in VERIFIED_TEXTS:
            assert unverified_values(text, RESULTS) == [], text

    @tc("TC_7.3.2")
    def test_unverified_values_not_in_the_results(self, tc):
        for text, wrong in REPORTED:
            assert unverified_values(text, RESULTS) == wrong, text

    @tc("TC_7.3.3")
    def test_unverified_values_without_results(self, tc):
        assert unverified_values("Il tuo STS è 50 €.", AllowedValues([])) == ["50"]

    @tc("TC_7.3.4")
    def test_unverified_values_text_without_numbers(self, tc):
        assert unverified_values("Di quale importo parliamo?", AllowedValues([])) == []

    @tc("TC_7.3.5")
    def test_unverified_values_boolean_is_not_a_number(self, tc):
        allowed = AllowedValues([{"postpone_to_next_income": True}])

        assert unverified_values("Ti resta 1 €.", allowed) == ["1"]

    @tc("TC_7.3.6")
    def test_unverified_values_impossible_date_in_the_results(self, tc):
        allowed = AllowedValues([{"critical_date": "2026-02-30"}])

        assert allowed.dates == set()
        assert unverified_values("Il 30/02/2026.", allowed) == ["30/02/2026"]

    @tc("TC_7.3.7")
    def test_unverified_values_impossible_date_with_year(self, tc):
        assert unverified_values("Il 31/02/2026 non esiste.", ALLOWED) == ["31/02/2026"]

    @tc("TC_7.3.8")
    def test_unverified_values_two_digit_year(self, tc):
        assert unverified_values("La Data Critica è il 30/11/26.", ALLOWED) == []

    @tc("TC_7.3.9")
    def test_unverified_values_negative_amount(self, tc):
        assert unverified_values("Il saldo sarebbe -180,00 €.", ALLOWED) == []
