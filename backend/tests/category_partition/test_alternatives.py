"""Category partition tests of the Alternative Simulator (SS6, RF_PRE_3).

Only the pure logic of app.service.simulation.alternative_simulator is tested here, without
database: installment_amount, AlternativeSimulator.evaluate_best_option and
AlternativeSimulator._active_installments, plus the validation of the request DTOs.
The behaviour on the projection (SC_RF_PRE_3) is covered by tests/simulation/test_alternatives_api.py.
"""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.api.dto.simulation.schema import AlternativesRequest, ApplyOptionRequest
from app.service.simulation.alternative_simulator import (
    AlternativeSimulator,
    installment_amount,
)

CENT = Decimal("0.01")


def _request(**overrides) -> AlternativesRequest:
    payload = {
        "amount": Decimal("900.00"),
        "expense_date": date(2026, 12, 7),
        "id_category": 1,
    }
    payload.update(overrides)
    return AlternativesRequest(**payload)


def _option(mode: str, minimum_balance: str) -> SimpleNamespace:
    # evaluate_best_option reads only `mode` and `minimum_balance`
    return SimpleNamespace(mode=mode, minimum_balance=Decimal(minimum_balance))


def _rule(
    amount: str,
    first: date,
    end: date | None = None,
    is_installment: bool = True,
    id_rule: int | None = 1,
    frequency: str = "monthly",
) -> SimpleNamespace:
    return SimpleNamespace(
        amount=Decimal(amount),
        first_occurrence_date=first,
        end_date=end,
        is_installment=is_installment,
        id_recurring_rule=id_rule,
        frequency=frequency,
    )


# ---------------------------------------------------------------------------
# installment_amount (TC_4.2.1 - TC_4.2.5)
# ---------------------------------------------------------------------------


def test_installment_amount_zero_taeg_exact_division() -> None:
    """TC_4.2.1: TAEG 0% e importo divisibile esattamente."""
    assert installment_amount(Decimal("900.00"), 3, Decimal("0")) == Decimal("300.00")


def test_installment_amount_zero_taeg_rounds_to_cents() -> None:
    """TC_4.2.2: TAEG 0% con divisione non esatta, arrotondata al centesimo."""
    assert installment_amount(Decimal("100.00"), 3, Decimal("0")) == Decimal("33.33")


def test_installment_amount_zero_taeg_rounds_half_up() -> None:
    """TC_4.2.3: TAEG 0%, metà centesimo arrotondata per eccesso (0.025 -> 0.03)."""
    assert installment_amount(Decimal("0.05"), 2, Decimal("0")) == Decimal("0.03")


@pytest.mark.parametrize("installments", [2, 3, 12, 24])
@pytest.mark.parametrize("taeg", [Decimal("0.5"), Decimal("12"), Decimal("29.9")])
def test_installment_amount_positive_taeg_repays_the_loan(
    installments: int, taeg: Decimal
) -> None:
    """TC_4.2.4: con TAEG > 0 la rata costa più della quota capitale e ammortizza il prestito.

    Il tasso mensile equivalente è (1 + TAEG)^(1/12) - 1: pagando la rata costante, il debito
    residuo dopo l'ultima rata deve essere (quasi) nullo.
    """
    amount = Decimal("1000.00")
    rate = installment_amount(amount, installments, taeg)
    monthly = (1 + taeg / 100) ** (Decimal(1) / 12) - 1

    assert rate > (amount / installments).quantize(CENT, rounding=ROUND_HALF_UP)

    balance = amount
    for _ in range(installments):
        balance = balance * (1 + monthly) - rate
    # l'arrotondamento al centesimo della rata può lasciare al più pochi centesimi
    assert abs(balance) <= Decimal("0.01") * installments


def test_installment_amount_grows_with_taeg() -> None:
    """TC_4.2.5: a parità di importo e rate, un TAEG maggiore dà una rata maggiore."""
    low = installment_amount(Decimal("900.00"), 6, Decimal("5"))
    high = installment_amount(Decimal("900.00"), 6, Decimal("15"))

    assert high > low > Decimal("150.00")


# ---------------------------------------------------------------------------
# AlternativeSimulator.evaluate_best_option (TC_4.2.6 - TC_4.2.10)
# ---------------------------------------------------------------------------


def test_best_option_highest_minimum_balance() -> None:
    """TC_4.2.6: vince la modalità con il Saldo Minimo più alto (scenario SC_RF_PRE_3)."""
    options = [
        _option("immediate", "-50.00"),
        _option("postponed", "850.00"),
        _option("installments", "550.00"),
    ]

    assert AlternativeSimulator.evaluate_best_option(options) == "postponed"


def test_best_option_single_mode() -> None:
    """TC_4.2.7: una sola modalità richiesta -> è la migliore, anche con saldo negativo."""
    assert (
        AlternativeSimulator.evaluate_best_option([_option("immediate", "-300.00")]) == "immediate"
    )


def test_best_option_tie_prefers_first_in_mode_order() -> None:
    """TC_4.2.8: a parità di Saldo Minimo vince la prima in ordine immediate>postponed>installments."""
    options = [
        _option("installments", "400.00"),
        _option("postponed", "400.00"),
    ]

    assert AlternativeSimulator.evaluate_best_option(options) == "postponed"


def test_best_option_three_way_tie_is_immediate() -> None:
    """TC_4.2.9: pareggio tra tutte le modalità -> immediate."""
    options = [
        _option("installments", "100.00"),
        _option("postponed", "100.00"),
        _option("immediate", "100.00"),
    ]

    assert AlternativeSimulator.evaluate_best_option(options) == "immediate"


def test_best_option_all_negative_picks_least_negative() -> None:
    """TC_4.2.10: tutti i saldi negativi -> il meno negativo."""
    options = [
        _option("immediate", "-500.00"),
        _option("postponed", "-120.00"),
        _option("installments", "-300.00"),
    ]

    assert AlternativeSimulator.evaluate_best_option(options) == "postponed"


# ---------------------------------------------------------------------------
# AlternativeSimulator._active_installments (TC_4.2.11 - TC_4.2.16)
# ---------------------------------------------------------------------------


def test_active_installments_no_rules() -> None:
    """TC_4.2.11: nessuna regola ricorrente -> 0.00."""
    assert AlternativeSimulator._active_installments([], date(2026, 12, 7)) == Decimal("0.00")


def test_active_installments_ignores_non_installment_rules() -> None:
    """TC_4.2.12: le regole ricorrenti che non sono rate (es. affitto) non contano."""
    rules = [_rule("650.00", date(2026, 11, 5), is_installment=False)]

    assert AlternativeSimulator._active_installments(rules, date(2026, 12, 7)) == Decimal("0.00")


def test_active_installments_ignores_hypothetical_plan() -> None:
    """TC_4.2.13: il piano ipotetico della simulazione (senza id) non è un piano esistente."""
    rules = [_rule("300.00", date(2026, 12, 7), id_rule=None)]

    assert AlternativeSimulator._active_installments(rules, date(2026, 12, 7)) == Decimal("0.00")


def test_active_installments_counts_installment_in_month() -> None:
    """TC_4.2.14: una rata esistente con scadenza nel mese del pagamento viene sommata."""
    rules = [_rule("300.00", date(2026, 11, 20), end=date(2027, 1, 20))]

    assert AlternativeSimulator._active_installments(rules, date(2026, 12, 7)) == Decimal("300.00")


def test_active_installments_sums_multiple_plans() -> None:
    """TC_4.2.15: più piani a rate attivi nello stesso mese -> somma degli importi."""
    rules = [
        _rule("300.00", date(2026, 11, 20), end=date(2027, 1, 20), id_rule=1),
        _rule("50.50", date(2026, 12, 28), end=date(2027, 5, 28), id_rule=2),
    ]

    assert AlternativeSimulator._active_installments(rules, date(2026, 12, 7)) == Decimal("350.50")


@pytest.mark.parametrize(
    "first, end",
    [
        (date(2026, 1, 15), date(2026, 11, 15)),  # terminato prima del mese
        (date(2027, 1, 15), date(2027, 6, 15)),  # inizia dopo il mese
    ],
)
def test_active_installments_plan_outside_month(first: date, end: date) -> None:
    """TC_4.2.16: piano già concluso o non ancora iniziato nel mese -> 0.00."""
    rules = [_rule("300.00", first, end=end)]

    assert AlternativeSimulator._active_installments(rules, date(2026, 12, 7)) == Decimal("0.00")


# ---------------------------------------------------------------------------
# AlternativesRequest / ApplyOptionRequest (TC_4.2.17 - TC_4.2.20)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "overrides",
    [
        {},  # solo modalità immediata
        {"postpone_to_next_income": True},
        {"postponed_date": date(2027, 1, 15)},
        {"installments": 2, "taeg": Decimal("0")},
        {"installments": 24, "taeg": Decimal("9.5")},
        {"postpone_to_next_income": True, "installments": 3, "taeg": Decimal("0")},
    ],
)
def test_request_valid_combinations(overrides: dict) -> None:
    """TC_4.2.17: combinazioni valide di modalità (rate ai limiti 2 e 24)."""
    assert _request(**overrides).amount == Decimal("900.00")


@pytest.mark.parametrize(
    "overrides",
    [
        {"installments": 25, "taeg": Decimal("0")},
        {"installments": 1, "taeg": Decimal("0")},
        {"installments": 3},  # TAEG mancante
        {"taeg": Decimal("5")},  # numero di rate mancante
        {"installments": 3, "taeg": Decimal("-1")},
        {"postpone_to_next_income": True, "postponed_date": date(2027, 1, 15)},
    ],
)
def test_request_invalid_combinations(overrides: dict) -> None:
    """TC_4.2.18: parametri non validi (rate fuori 2-24, TAEG assente o negativo, postpone doppio)."""
    with pytest.raises(ValidationError):
        _request(**overrides)


@pytest.mark.parametrize("amount", [Decimal("0.00"), Decimal("-10.00")])
def test_request_invalid_amount(amount: Decimal) -> None:
    """TC_4.2.19: importo nullo o negativo."""
    with pytest.raises(ValidationError):
        _request(amount=amount)


def test_apply_request_installments_requires_installment_params() -> None:
    """TC_4.2.20: applicare la modalità 'installments' senza numero di rate è rifiutato."""
    with pytest.raises(ValidationError):
        ApplyOptionRequest(
            amount=Decimal("900.00"),
            expense_date=date(2026, 12, 7),
            id_category=1,
            mode="installments",
            name="Portatile",
        )