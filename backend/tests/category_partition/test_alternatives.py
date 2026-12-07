from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.api.dto.alternatives.alternatives_dto import (
    AlternativeSimulationRequest,
    ImmediatePurchaseResult,
    InstallmentOptionInput,
    InstallmentPurchaseResult,
    PostponedPurchaseResult,
)
from app.service.alternatives.alternatives_service import AlternativesService


def _base_request(**overrides) -> AlternativeSimulationRequest:
    payload = {
        "item_name": "Bene di test",
        "amount": Decimal("1000.00"),
        "current_balance": Decimal("2500.00"),
        "monthly_net_savings": Decimal("400.00"),
        "safety_buffer": Decimal("1000.00"),
    }
    payload.update(overrides)
    return AlternativeSimulationRequest(**payload)


def _make_installment_result(
    months: int,
    taeg: Decimal,
    sustainable: bool = True,
    tan: Decimal = Decimal("0.00"),
) -> InstallmentPurchaseResult:
    return InstallmentPurchaseResult(
        months=months,
        tan_percentage=tan,
        taeg_percentage=taeg,
        monthly_installment=Decimal("100.00"),
        total_interest=Decimal("0.00"),
        total_fees=Decimal("0.00"),
        total_cost=Decimal("600.00"),
        sustainable=sustainable,
        summary=f"{months} rate",
    )


# ---------------------------------------------------------------------------
# AlternativesService.simulate (TC_4.2.1 - TC_4.2.4)
# ---------------------------------------------------------------------------


def test_simulate_default_installment_options() -> None:
    """TC_4.2.1: simulate con installment_options omesso e safety_buffer=0.00."""
    service = AlternativesService()
    req = AlternativeSimulationRequest(
        item_name="X",
        amount=Decimal("1000.00"),
        current_balance=Decimal("2500.00"),
        monthly_net_savings=Decimal("400.00"),
        safety_buffer=Decimal("0.00"),
    )

    res = service.simulate(req, reference_date=date(2026, 11, 25))

    assert res.item_name == "X"
    assert res.amount == Decimal("1000.00")
    assert res.immediate.feasible is True
    assert res.postponed.feasible is True
    assert len(res.installments) == 2
    assert res.installments[0].months == 6
    assert res.installments[0].tan_percentage == Decimal("0.00")
    assert res.installments[1].months == 12
    assert res.installments[1].tan_percentage == Decimal("5.90")
    assert res.recommended_strategy == "immediate"


def test_simulate_empty_installment_options() -> None:
    """TC_4.2.2: item_name al limite massimo (120 caratteri) e installment_options=[]."""
    service = AlternativesService()
    max_name = "A" * 120
    req = AlternativeSimulationRequest(
        item_name=max_name,
        amount=Decimal("500.00"),
        current_balance=Decimal("1200.00"),
        monthly_net_savings=Decimal("300.00"),
        safety_buffer=Decimal("1000.00"),
        installment_options=[],
    )

    res = service.simulate(req, reference_date=date(2026, 11, 25))

    assert res.item_name == max_name
    assert len(res.item_name) == 120
    assert res.installments == []
    assert res.immediate.feasible is False
    assert res.postponed.feasible is True
    assert res.recommended_strategy == "postponed"


def test_simulate_explicit_installment_options() -> None:
    """TC_4.2.3: opzioni esplicite multiple mantenute nello stesso ordine della richiesta."""
    service = AlternativesService()
    options = [
        InstallmentOptionInput(months=3, tan_percentage=Decimal("0.00")),
        InstallmentOptionInput(months=18, tan_percentage=Decimal("4.50")),
        InstallmentOptionInput(months=24, tan_percentage=Decimal("7.20")),
    ]
    req = AlternativeSimulationRequest(
        item_name="X",
        amount=Decimal("600.00"),
        current_balance=Decimal("800.00"),
        monthly_net_savings=Decimal("500.00"),
        safety_buffer=Decimal("500.00"),
        installment_options=options,
    )

    res = service.simulate(req, reference_date=date(2026, 11, 25))

    assert [inst.months for inst in res.installments] == [3, 18, 24]
    assert [inst.tan_percentage for inst in res.installments] == [
        Decimal("0.00"),
        Decimal("4.50"),
        Decimal("7.20"),
    ]
    assert res.immediate is not None
    assert res.postponed is not None
    assert res.recommended_strategy == "installments_3m"


@pytest.mark.parametrize(
    "invalid_kwargs",
    [
        {"item_name": ""},
        {"item_name": "A" * 121},
        {"amount": Decimal("0.00")},
        {"amount": Decimal("-10.00")},
        {"safety_buffer": Decimal("-0.01")},
    ],
)
def test_simulate_invalid_request(invalid_kwargs: dict) -> None:
    """TC_4.2.4: validazione Pydantic su campi non validi di AlternativeSimulationRequest."""
    with pytest.raises(ValidationError):
        _base_request(**invalid_kwargs)


# ---------------------------------------------------------------------------
# AlternativesService._evaluate_immediate (TC_4.2.5 - TC_4.2.7)
# ---------------------------------------------------------------------------


def test_evaluate_immediate_balance_at_or_above_buffer() -> None:
    """TC_4.2.5: saldo residuo sopra o pari al safety_buffer."""
    service = AlternativesService()
    req = _base_request(
        current_balance=Decimal("2500.00"),
        amount=Decimal("1000.00"),
        safety_buffer=Decimal("1000.00"),
    )

    res = service._evaluate_immediate(req)

    assert res.balance_after == Decimal("1500.00")
    assert res.feasible is True
    assert res.below_safety_buffer is False
    assert res.shortfall == Decimal("0.00")


def test_evaluate_immediate_balance_below_buffer() -> None:
    """TC_4.2.6: saldo residuo positivo ma inferiore al safety_buffer."""
    service = AlternativesService()
    req = _base_request(
        current_balance=Decimal("1100.00"),
        amount=Decimal("200.00"),
        safety_buffer=Decimal("1000.00"),
    )

    res = service._evaluate_immediate(req)

    assert res.balance_after == Decimal("900.00")
    assert res.feasible is False
    assert res.below_safety_buffer is True
    assert res.shortfall == Decimal("100.00")


def test_evaluate_immediate_negative_balance() -> None:
    """TC_4.2.7: saldo residuo negativo."""
    service = AlternativesService()
    req = _base_request(
        current_balance=Decimal("500.00"),
        amount=Decimal("800.00"),
        safety_buffer=Decimal("1000.00"),
    )

    res = service._evaluate_immediate(req)

    assert res.balance_after == Decimal("-300.00")
    assert res.feasible is False
    assert res.below_safety_buffer is True
    assert res.shortfall == Decimal("1300.00")


# ---------------------------------------------------------------------------
# AlternativesService._evaluate_postponed (TC_4.2.8 - TC_4.2.11)
# ---------------------------------------------------------------------------


def test_evaluate_postponed_already_funded() -> None:
    """TC_4.2.8: liquidità sopra il safety_buffer già sufficiente (0 mesi)."""
    service = AlternativesService()
    today = date(2026, 11, 25)
    req = _base_request(
        current_balance=Decimal("2500.00"),
        amount=Decimal("1000.00"),
        safety_buffer=Decimal("1000.00"),
        monthly_net_savings=Decimal("0.00"),
        postponed_target_date=date(2027, 5, 1),
    )

    res = service._evaluate_postponed(req, today)

    assert res.feasible is True
    assert res.months_needed == 0
    assert res.estimated_purchase_date == today
    assert res.monthly_allocation == Decimal("0.00")


@pytest.mark.parametrize(
    "monthly_net_savings",
    [Decimal("0.00"), Decimal("-150.00")],
)
def test_evaluate_postponed_without_positive_savings(monthly_net_savings: Decimal) -> None:
    """TC_4.2.9: risparmio netto mensile nullo o negativo con importo da accumulare > 0."""
    service = AlternativesService()
    today = date(2026, 11, 25)
    req = _base_request(
        current_balance=Decimal("1000.00"),
        amount=Decimal("500.00"),
        safety_buffer=Decimal("1000.00"),
        monthly_net_savings=monthly_net_savings,
    )

    res = service._evaluate_postponed(req, today)

    assert res.feasible is False
    assert res.months_needed is None
    assert res.estimated_purchase_date is None
    assert res.monthly_allocation == Decimal("0.00")


def test_evaluate_postponed_standard_allocation() -> None:
    """TC_4.2.10: allocazione standard al 70% del risparmio netto mensile."""
    service = AlternativesService()
    today = date(2026, 11, 25)
    req = _base_request(
        current_balance=Decimal("900.00"),
        amount=Decimal("500.00"),
        safety_buffer=Decimal("1000.00"),
        monthly_net_savings=Decimal("1000.00"),
    )

    res = service._evaluate_postponed(req, today)

    assert res.feasible is True
    assert res.monthly_allocation == Decimal("700.00")
    assert res.months_needed == 1
    assert res.estimated_purchase_date == date(2026, 12, 25)


def test_evaluate_postponed_rounding_fallback_and_month_end() -> None:
    """TC_4.2.11: fallback quando il 70% arrotonda a 0.00 e gestione fine mese."""
    service = AlternativesService()
    today = date(2027, 1, 31)
    req = _base_request(
        current_balance=Decimal("999.99"),
        amount=Decimal("0.01"),
        safety_buffer=Decimal("1000.00"),
        monthly_net_savings=Decimal("0.007"),
    )

    res = service._evaluate_postponed(req, today)

    assert res.feasible is True
    assert res.monthly_allocation == Decimal("0.01")
    assert res.months_needed == 2
    assert res.estimated_purchase_date == date(2027, 3, 31)


# ---------------------------------------------------------------------------
# AlternativesService._evaluate_installment (TC_4.2.12 - TC_4.2.17)
# ---------------------------------------------------------------------------


def test_evaluate_installment_zero_tan_without_fees() -> None:
    """TC_4.2.12: rateizzazione a TAN 0% senza commissioni e sostenibile."""
    service = AlternativesService()
    req = _base_request(
        amount=Decimal("900.00"),
        monthly_net_savings=Decimal("700.00"),
    )
    opt = InstallmentOptionInput(
        months=3,
        tan_percentage=Decimal("0.00"),
        upfront_fee=Decimal("0.00"),
        monthly_fee=Decimal("0.00"),
    )

    res = service._evaluate_installment(req, opt)

    assert res.monthly_installment == Decimal("300.00")
    assert res.total_fees == Decimal("0.00")
    assert res.total_cost == Decimal("900.00")
    assert res.total_interest == Decimal("0.00")
    assert res.taeg_percentage == Decimal("0.00")
    assert res.sustainable is True


def test_evaluate_installment_positive_tan_and_fees() -> None:
    """TC_4.2.13: rateizzazione con TAN positivo e commissioni iniziali/mensili."""
    service = AlternativesService()
    req = _base_request(
        amount=Decimal("1200.00"),
        monthly_net_savings=Decimal("500.00"),
    )
    opt = InstallmentOptionInput(
        months=12,
        tan_percentage=Decimal("6.00"),
        upfront_fee=Decimal("20.00"),
        monthly_fee=Decimal("1.50"),
    )

    res = service._evaluate_installment(req, opt)

    assert res.monthly_installment == Decimal("104.78")
    assert res.total_fees == Decimal("38.00")
    assert res.total_cost == Decimal("1277.36")
    assert res.total_interest == Decimal("39.36")
    assert res.taeg_percentage > Decimal("6.00")
    assert res.sustainable is True


@pytest.mark.parametrize(
    "monthly_net_savings",
    [Decimal("0.00"), Decimal("-100.00")],
)
def test_evaluate_installment_non_positive_savings(monthly_net_savings: Decimal) -> None:
    """TC_4.2.14: rata calcolata anche se monthly_net_savings <= 0, ma sustainable=False."""
    service = AlternativesService()
    req = _base_request(
        amount=Decimal("600.00"),
        monthly_net_savings=monthly_net_savings,
    )
    opt = InstallmentOptionInput(
        months=6,
        tan_percentage=Decimal("0.00"),
        upfront_fee=Decimal("0.00"),
        monthly_fee=Decimal("0.00"),
    )

    res = service._evaluate_installment(req, opt)

    assert res.monthly_installment == Decimal("100.00")
    assert res.sustainable is False


def test_evaluate_installment_payment_above_sustainability_threshold() -> None:
    """TC_4.2.15: rata mensile superiore al 50% di monthly_net_savings -> sustainable=False."""
    service = AlternativesService()
    req = _base_request(
        amount=Decimal("600.00"),
        monthly_net_savings=Decimal("190.00"),  # soglia 50% = 95.00 < 100.00
    )
    opt = InstallmentOptionInput(
        months=6,
        tan_percentage=Decimal("0.00"),
        upfront_fee=Decimal("0.00"),
        monthly_fee=Decimal("0.00"),
    )

    res = service._evaluate_installment(req, opt)

    assert res.monthly_installment == Decimal("100.00")
    assert res.sustainable is False


@pytest.mark.parametrize(
    "upfront_fee",
    [Decimal("300.00"), Decimal("350.00")],
)
def test_evaluate_installment_non_positive_net_credit(upfront_fee: Decimal) -> None:
    """TC_4.2.16: upfront_fee >= amount -> credito netto non positivo e TAEG=0.00%."""
    service = AlternativesService()
    req = _base_request(
        amount=Decimal("300.00"),
        monthly_net_savings=Decimal("500.00"),
    )
    opt = InstallmentOptionInput(
        months=3,
        tan_percentage=Decimal("0.00"),
        upfront_fee=upfront_fee,
        monthly_fee=Decimal("0.00"),
    )

    res = service._evaluate_installment(req, opt)

    assert res.taeg_percentage == Decimal("0.00")


@pytest.mark.parametrize(
    "invalid_option_kwargs",
    [
        {"months": 1},
        {"months": 121},
        {"tan_percentage": Decimal("-0.01")},
        {"tan_percentage": Decimal("100.01")},
        {"upfront_fee": Decimal("-1.00")},
        {"monthly_fee": Decimal("-0.50")},
    ],
)
def test_evaluate_installment_invalid_option(invalid_option_kwargs: dict) -> None:
    """TC_4.2.17: validazione Pydantic su campi non validi di InstallmentOptionInput."""
    with pytest.raises(ValidationError):
        InstallmentOptionInput(**invalid_option_kwargs)


# ---------------------------------------------------------------------------
# AlternativesService._pick_recommendation (TC_4.2.18 - TC_4.2.23)
# ---------------------------------------------------------------------------


def test_pick_recommendation_immediate_priority() -> None:
    """TC_4.2.18: priorità assoluta a 'immediate' se feasible=True."""
    service = AlternativesService()
    immediate = ImmediatePurchaseResult(
        feasible=True,
        balance_after=Decimal("500.00"),
        below_safety_buffer=False,
        shortfall=Decimal("0.00"),
        summary="OK",
    )
    postponed = PostponedPurchaseResult(
        feasible=True,
        months_needed=1,
        estimated_purchase_date=date(2026, 12, 25),
        monthly_allocation=Decimal("200.00"),
        summary="Postponed",
    )
    installments = [_make_installment_result(months=3, taeg=Decimal("0.00"), sustainable=True)]

    assert service._pick_recommendation(immediate, postponed, installments) == "immediate"


def test_pick_recommendation_first_zero_taeg_installment() -> None:
    """TC_4.2.19: sceglie la prima rata sostenibile a TAEG 0.00% nella lista."""
    service = AlternativesService()
    immediate = ImmediatePurchaseResult(
        feasible=False,
        balance_after=Decimal("-100.00"),
        below_safety_buffer=True,
        shortfall=Decimal("600.00"),
        summary="No",
    )
    postponed = PostponedPurchaseResult(
        feasible=True,
        months_needed=2,
        estimated_purchase_date=date(2027, 1, 25),
        monthly_allocation=Decimal("300.00"),
        summary="Postponed",
    )
    installments = [
        _make_installment_result(months=3, taeg=Decimal("0.00"), sustainable=False),
        _make_installment_result(months=6, taeg=Decimal("0.00"), sustainable=True),
        _make_installment_result(months=12, taeg=Decimal("0.00"), sustainable=True),
    ]

    assert service._pick_recommendation(immediate, postponed, installments) == "installments_6m"


def test_pick_recommendation_postponed_within_six_months() -> None:
    """TC_4.2.20: sceglie 'postponed' se feasible=True e months_needed <= 6 (senza rate TAEG 0)."""
    service = AlternativesService()
    immediate = ImmediatePurchaseResult(
        feasible=False,
        balance_after=Decimal("-100.00"),
        below_safety_buffer=True,
        shortfall=Decimal("600.00"),
        summary="No",
    )
    postponed = PostponedPurchaseResult(
        feasible=True,
        months_needed=6,
        estimated_purchase_date=date(2027, 5, 25),
        monthly_allocation=Decimal("100.00"),
        summary="Postponed 6m",
    )
    installments = [
        _make_installment_result(
            months=12, taeg=Decimal("5.90"), sustainable=True, tan=Decimal("5.00")
        )
    ]

    assert service._pick_recommendation(immediate, postponed, installments) == "postponed"


def test_pick_recommendation_lowest_taeg_installment() -> None:
    """TC_4.2.21: sceglie la rata sostenibile con TAEG minore (mantenendo la prima a parità)."""
    service = AlternativesService()
    immediate = ImmediatePurchaseResult(
        feasible=False,
        balance_after=Decimal("-100.00"),
        below_safety_buffer=True,
        shortfall=Decimal("600.00"),
        summary="No",
    )
    postponed = PostponedPurchaseResult(
        feasible=True,
        months_needed=8,
        estimated_purchase_date=date(2027, 7, 25),
        monthly_allocation=Decimal("75.00"),
        summary="Postponed 8m",
    )
    installments = [
        _make_installment_result(
            months=6, taeg=Decimal("8.50"), sustainable=True, tan=Decimal("8.00")
        ),
        _make_installment_result(
            months=12, taeg=Decimal("4.20"), sustainable=True, tan=Decimal("4.00")
        ),
        _make_installment_result(
            months=18, taeg=Decimal("4.20"), sustainable=True, tan=Decimal("4.00")
        ),
    ]

    assert service._pick_recommendation(immediate, postponed, installments) == "installments_12m"


def test_pick_recommendation_postponed_over_six_months() -> None:
    """TC_4.2.22: sceglie 'postponed' anche oltre 6 mesi se non ci sono rate sostenibili."""
    service = AlternativesService()
    immediate = ImmediatePurchaseResult(
        feasible=False,
        balance_after=Decimal("-100.00"),
        below_safety_buffer=True,
        shortfall=Decimal("600.00"),
        summary="No",
    )
    postponed = PostponedPurchaseResult(
        feasible=True,
        months_needed=9,
        estimated_purchase_date=date(2027, 8, 25),
        monthly_allocation=Decimal("70.00"),
        summary="Postponed 9m",
    )
    installments = [
        _make_installment_result(
            months=12, taeg=Decimal("5.90"), sustainable=False, tan=Decimal("5.00")
        )
    ]

    assert service._pick_recommendation(immediate, postponed, installments) == "postponed"


def test_pick_recommendation_no_feasible_strategy() -> None:
    """TC_4.2.23: restituisce 'not_recommended' quando nessuna strategia è fattibile/sostenibile."""
    service = AlternativesService()
    immediate = ImmediatePurchaseResult(
        feasible=False,
        balance_after=Decimal("-100.00"),
        below_safety_buffer=True,
        shortfall=Decimal("600.00"),
        summary="No",
    )
    postponed = PostponedPurchaseResult(
        feasible=False,
        months_needed=None,
        estimated_purchase_date=None,
        monthly_allocation=Decimal("0.00"),
        summary="No",
    )
    installments = [
        _make_installment_result(months=6, taeg=Decimal("0.00"), sustainable=False),
        _make_installment_result(
            months=12, taeg=Decimal("5.90"), sustainable=False, tan=Decimal("5.00")
        ),
    ]

    assert service._pick_recommendation(immediate, postponed, installments) == "not_recommended"
