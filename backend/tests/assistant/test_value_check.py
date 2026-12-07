"""Check of the numeric values of the answer (RNF_AF_7, RNF_AF_5).

Category Partition specification (RNF_OP_1) of `unverified_values(text, allowed)`:

Parameters (one numeric value of the text)
  type          amount | date | percentage | bare day or year of a result date | none [single]
  format        amount: plain 600 | Italian decimals 180,00 | thousands 1.234,50
                | dot decimals 180.00 | negative -50
                date: dd/mm/yyyy | dd/mm | yyyy-mm-dd | "27 dicembre 2026" | "27 dicembre"
                | impossible date 31/02 [error]
  presence      in the results [property Known] | not in the results [error]
Environment
  results       some | none

Test frames
  TF01 every type and format but the minus sign (TF09), in the results [property Known]
  TF02 values not in the results, impossible date [error] (one case per parameter)
  TF03 results: none → every number is reported
  TF04 type: none [single] → nothing to verify
  TF05 boolean in the results is not a number      TF06 impossible ISO date in the results
  TF07 impossible date with year [error]            TF08 two-digit year
  TF09 negative amount (the sign is ignored)

The test cases of the TCS (TC_7.3.x, derived from the Category Partition of the Test Plan) are in
tests/category_partition/test_value_check.py.
"""

import pytest

from app.service.assistant.value_check import AllowedValues, unverified_values

RESULTS = [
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
ALLOWED = AllowedValues(RESULTS)


@pytest.mark.parametrize(
    "text",
    [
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
    ],
)
def test_tf01_values_in_the_results_are_verified(text):
    assert unverified_values(text, ALLOWED) == []


@pytest.mark.parametrize(
    ("text", "wrong"),
    [
        ("Ti resterebbero 420 € disponibili.", ["420"]),  # computed by the model
        ("Il Saldo Minimo sarebbe 180,50 €.", ["180,50"]),  # altered decimals
        ("La Data Critica è il 29/11/2026.", ["29/11/2026"]),
        ("La Data Critica è il 29 novembre.", ["29 novembre"]),
        ("Il TAEG sarebbe il 6%.", ["6"]),
        ("Data critica: 2026-11-29.", ["2026-11-29"]),
        ("Il 31/02 non esiste.", ["31/02"]),
        ("Hai speso 1.500 € e ne restano 600.", ["1.500"]),
    ],
)
def test_tf02_values_not_in_the_results_are_reported(text, wrong):
    assert unverified_values(text, ALLOWED) == wrong


def test_tf03_without_results_every_number_is_unverified():
    assert unverified_values("Il tuo STS è 50 €.", AllowedValues([])) == ["50"]


def test_tf04_text_without_numbers_needs_no_results():
    assert unverified_values("Di quale importo parliamo?", AllowedValues([])) == []


def test_tf05_boolean_in_the_results_is_not_a_number():
    assert unverified_values("Ti resta 1 €.", AllowedValues([{"flag": True}])) == ["1"]


def test_tf06_impossible_iso_date_in_the_results_is_not_a_date():
    allowed = AllowedValues([{"critical_date": "2026-02-30"}])
    assert unverified_values("Il 30/02/2026.", allowed) == ["30/02/2026"]


def test_tf07_impossible_date_with_year_is_reported():
    assert unverified_values("Il 31/02/2026 non esiste.", ALLOWED) == ["31/02/2026"]


def test_tf08_two_digit_year_is_verified():
    assert unverified_values("La Data Critica è il 30/11/26.", ALLOWED) == []


def test_tf09_negative_amount_is_verified():
    assert unverified_values("Il saldo sarebbe -180,00 €.", ALLOWED) == []
