from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from app.api.dto.cashflow.schema import DailyBalanceRead, ProjectionRead
from app.api.dto.simulation.schema import (
    AlternativesRequest,
    ApplyOptionRequest,
    PaymentOptionRead,
)
from app.models.recurring_rule.recurring_rule_model import RecurringRule
from app.service.cashflow.cashflow_service import CashFlowResult
from app.service.simulation import messages as msg
from app.service.simulation.alternative_simulator import (
    AlternativeSimulator,
    installment_amount,
)

TODAY = date(2026, 11, 25)
HORIZON_END = TODAY + timedelta(days=29)
CRITICAL = date(2026, 11, 30)


def _base_request(**overrides) -> AlternativesRequest:
    payload = {
        "amount": Decimal("1000.00"),
        "expense_date": date(2026, 11, 26),
        "id_category": 1,
        "postponed_date": None,
        "postpone_to_next_income": False,
        "installments": 6,
        "taeg": Decimal("5.00"),
    }
    payload.update(overrides)
    return AlternativesRequest(**payload)


def _make_option(
    mode: str,
    minimum_balance: str,
    payment_date: date = TODAY,
    total_cost: str = "1000.00",
    risk_level: str = "Sostenibile",
    installments: int | None = None,
    installment_amt: str | None = None,
    taeg: str | None = None,
    active_installments_in_month: str = "0.00",
) -> PaymentOptionRead:
    min_dec = Decimal(minimum_balance)
    proj = ProjectionRead(
        daily_balances=[DailyBalanceRead(date=payment_date, balance=min_dec)],
        minimum_balance=min_dec,
        critical_date=CRITICAL,
        safe_to_spend=Decimal("250.00"),
        daily_safe_to_spend=Decimal("10.00"),
        risk_level=risk_level,
    )
    return PaymentOptionRead(
        mode=mode,
        payment_date=payment_date,
        installments=installments,
        installment_amount=Decimal(installment_amt) if installment_amt is not None else None,
        taeg=Decimal(taeg) if taeg is not None else None,
        total_cost=Decimal(total_cost),
        minimum_balance=min_dec,
        critical_date=CRITICAL,
        risk_level=risk_level,
        active_installments_in_month=Decimal(active_installments_in_month),
        projection=proj,
    )


def _make_simulator(
    *,
    settings=None,
    reconciled_balance=Decimal("2500.00"),
    income_rules=None,
    projection_min: str = "700.00",
    recurring_rules=None,
):
    if settings is None:
        settings = SimpleNamespace(horizon_days=30)

    class _Reader:
        async def get_projection_settings(self, _id_user):
            return settings

        async def get_reconciled_balance(self, _id_user, _today):
            return reconciled_balance

        async def get_income_rules(self, _id_user, _today):
            return list(income_rules or [])

    class _Dao:
        def __init__(self, reader):
            self._reader = reader

        def projection_reader(self):
            reader = self._reader

            class _Ctx:
                async def __aenter__(self_inner):
                    return reader

                async def __aexit__(self_inner, exc_type, exc, tb):
                    return False

            return _Ctx()

    whatif = SimpleNamespace(
        check_category=AsyncMock(return_value=None),
        check_date=lambda d, t, h: None,
    )
    planned = SimpleNamespace(
        create=AsyncMock(return_value=SimpleNamespace(id_planned_transaction=42)),
    )
    rules = SimpleNamespace(
        create_installment_plan=AsyncMock(return_value=SimpleNamespace(id_recurring_rule=99)),
    )

    sim = AlternativeSimulator(
        cashflow_dao=_Dao(_Reader()),
        whatif=whatif,
        planned=planned,
        rules=rules,
    )

    async def _fake_calc(_id_user, _today, scenario=None, reader=None, extend_to=None):
        min_val = Decimal(projection_min)
        if scenario is not None and getattr(scenario, "amount", None) is not None:
            min_val = min_val - Decimal("100.00")
        proj = ProjectionRead(
            daily_balances=[DailyBalanceRead(date=TODAY, balance=min_val)],
            minimum_balance=min_val,
            critical_date=CRITICAL,
            safe_to_spend=Decimal("200.00"),
            daily_safe_to_spend=Decimal("8.00"),
            risk_level="Sostenibile",
        )
        return CashFlowResult(
            projection=proj,
            safety_buffer=Decimal("300.00"),
            planned_movements=[],
            recurring_rules=list(recurring_rules or []),
        )

    sim.cashflow.calculate_cash_flow_result = _fake_calc
    return sim, planned, rules


# ---------------------------------------------------------------------------
# AlternativeSimulator.compare_alternatives & request validation (TC_4.2.1 - TC_4.2.4)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_compare_alternatives_immediate_only_default_modes() -> None:
    """TC_4.2.1: confronto con sole opzioni predefinite (immediate, senza posticipo o rate)."""
    sim, _, _ = _make_simulator()
    req = AlternativesRequest(
        amount=Decimal("1000.00"),
        expense_date=date(2026, 11, 26),
        id_category=1,
    )

    res = await sim.compare_alternatives(1, req, TODAY)

    assert res.expense.amount == Decimal("1000.00")
    assert [opt.mode for opt in res.options] == ["immediate"]
    assert res.best_mode == "immediate"


@pytest.mark.asyncio
async def test_compare_alternatives_postpone_to_next_income() -> None:
    """TC_4.2.2: posticipo alla prossima entrata ricorrente."""
    next_income_rule = RecurringRule(
        id_recurring_rule=10,
        type="income",
        amount=Decimal("1500.00"),
        frequency="monthly",
        first_occurrence_date=date(2026, 11, 28),
        end_date=None,
        last_processed_occurrence_date=None,
        status="active",
    )
    sim, _, _ = _make_simulator(income_rules=[next_income_rule])
    req = AlternativesRequest(
        amount=Decimal("500.00"),
        expense_date=date(2026, 11, 26),
        id_category=1,
        postpone_to_next_income=True,
    )

    res = await sim.compare_alternatives(1, req, TODAY)

    modes_and_dates = [(o.mode, o.payment_date) for o in res.options]
    assert modes_and_dates == [
        ("immediate", date(2026, 11, 26)),
        ("postponed", date(2026, 11, 28)),
    ]


@pytest.mark.asyncio
async def test_compare_alternatives_explicit_postponed_date_and_installments() -> None:
    """TC_4.2.3: opzioni esplicite (data di posticipo e rateizzazione) mantenute nell'ordine."""
    sim, _, _ = _make_simulator()
    postponed_day = date(2026, 12, 10)
    req = AlternativesRequest(
        amount=Decimal("600.00"),
        expense_date=date(2026, 11, 26),
        id_category=1,
        postponed_date=postponed_day,
        installments=6,
        taeg=Decimal("0.00"),
    )

    res = await sim.compare_alternatives(1, req, TODAY)

    assert [opt.mode for opt in res.options] == ["immediate", "postponed", "installments"]
    inst_opt = res.options[2]
    assert inst_opt.installments == 6
    assert inst_opt.installment_amount == Decimal("100.00")
    assert inst_opt.total_cost == Decimal("600.00")


@pytest.mark.parametrize(
    "invalid_kwargs",
    [
        {"amount": Decimal("0.00")},
        {"amount": Decimal("-10.00")},
        {"amount": Decimal("10.123")},
        {"installments": 1, "taeg": Decimal("5.00")},
        {"installments": 25, "taeg": Decimal("5.00")},
        {"installments": 6, "taeg": None},
        {"installments": None, "taeg": Decimal("5.00")},
        {"installments": 6, "taeg": Decimal("-0.01")},
        {
            "postponed_date": date(2026, 12, 10),
            "postpone_to_next_income": True,
        },
    ],
)
def test_simulate_invalid_request(invalid_kwargs: dict) -> None:
    """TC_4.2.4: validazione Pydantic su campi non validi di AlternativesRequest."""
    with pytest.raises(ValidationError):
        _base_request(**invalid_kwargs)


# ---------------------------------------------------------------------------
# installment_amount & _active_installments (TC_4.2.12 - TC_4.2.17)
# ---------------------------------------------------------------------------


def test_installment_amount_zero_taeg() -> None:
    """TC_4.2.12: rata costante a TAEG 0.00%."""
    assert installment_amount(Decimal("900.00"), 3, Decimal("0.00")) == Decimal("300.00")


def test_installment_amount_positive_taeg() -> None:
    """TC_4.2.13: rata costante con TAEG positivo."""
    amt = installment_amount(Decimal("1200.00"), 12, Decimal("6.00"))
    assert amt > Decimal("100.00")
    assert amt.as_tuple().exponent == -2


@pytest.mark.parametrize("installments", [6, 12, 24])
def test_installment_amount_various_durations(installments: int) -> None:
    """TC_4.2.14-4.2.16: calcolo rata su diverse durate valide."""
    amt = installment_amount(Decimal("600.00"), installments, Decimal("4.50"))
    assert amt > Decimal("0.00")


def test_active_installments_in_month() -> None:
    """TC_4.2.17: somma delle rate esistenti attive nel mese di riferimento."""
    active_rule = RecurringRule(
        id_recurring_rule=5,
        type="expense",
        amount=Decimal("120.00"),
        frequency="monthly",
        first_occurrence_date=date(2026, 10, 10),
        end_date=date(2027, 3, 10),
        last_processed_occurrence_date=None,
        is_installment=True,
        status="active",
    )
    non_installment_rule = RecurringRule(
        id_recurring_rule=6,
        type="expense",
        amount=Decimal("50.00"),
        frequency="monthly",
        first_occurrence_date=date(2026, 10, 15),
        end_date=None,
        last_processed_occurrence_date=None,
        is_installment=False,
        status="active",
    )
    total = AlternativeSimulator._active_installments(
        [active_rule, non_installment_rule], date(2026, 11, 20)
    )
    assert total == Decimal("120.00")


# ---------------------------------------------------------------------------
# AlternativeSimulator.evaluate_best_option (TC_4.2.18 - TC_4.2.23)
# ---------------------------------------------------------------------------


def test_evaluate_best_option_highest_minimum_balance() -> None:
    """TC_4.2.18: sceglie la modalità con Saldo Minimo più elevato."""
    options = [
        _make_option("immediate", "200.00"),
        _make_option("postponed", "550.00"),
        _make_option(
            "installments",
            "720.00",
            installments=6,
            installment_amt="105.00",
            taeg="8.00",
        ),
    ]
    assert AlternativeSimulator.evaluate_best_option(options) == "installments"


def test_evaluate_best_option_tie_breaks_by_mode_order() -> None:
    """TC_4.2.19-4.2.23: a parità di Saldo Minimo vince l'ordine MODE_ORDER."""
    options = [
        _make_option(
            "installments",
            "500.00",
            installments=6,
            installment_amt="100.00",
            taeg="0.00",
        ),
        _make_option("postponed", "500.00"),
        _make_option("immediate", "500.00"),
    ]
    assert AlternativeSimulator.evaluate_best_option(options) == "immediate"


@pytest.mark.asyncio
async def test_apply_option_creates_planned_or_installment_rule() -> None:
    """Verifica applicazione modalità immediata e a rate."""
    sim, planned, rules = _make_simulator()

    req_imm = ApplyOptionRequest(
        amount=Decimal("200.00"),
        expense_date=date(2026, 11, 26),
        id_category=1,
        mode="immediate",
        name="Cuffie",
    )
    res_imm = await sim.apply_option(1, req_imm, TODAY)
    assert res_imm.mode == "immediate"
    assert res_imm.id_planned_transaction == 42
    planned.create.assert_awaited_once()

    req_inst = ApplyOptionRequest(
        amount=Decimal("600.00"),
        expense_date=date(2026, 11, 26),
        id_category=1,
        installments=6,
        taeg=Decimal("0.00"),
        mode="installments",
        name="Monitor",
    )
    res_inst = await sim.apply_option(1, req_inst, TODAY)
    assert res_inst.mode == "installments"
    assert res_inst.id_recurring_rule == 99
    assert res_inst.amount == Decimal("100.00")
    assert msg.OPTION_APPLIED
    rules.create_installment_plan.assert_awaited_once()
