"""DTOs of SS6: What-if simulation (RF_PRE_2, RF_PRE_4) and Alternative Simulator (RF_PRE_3)."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.api.dto.cashflow.schema import ProjectionRead
from app.service.simulation import messages as msg

RiskLevel = Literal["Sostenibile", "Attenzione", "Critico"]


class SimulationRequest(BaseModel):
    """Hypothetical expense (UC_RF_PRE_2, step 3): amount, date and category."""

    amount: Decimal = Field(description="Importo della spesa, maggiore di zero")
    expense_date: date = Field(description="Data della spesa, tra oggi e la fine dell'orizzonte")
    id_category: int = Field(description="Categoria di uscita (predefinita o personale)")

    @field_validator("amount")
    @classmethod
    def _amount(cls, v: Decimal) -> Decimal:
        # 4.a1: amount <= 0 or not a number
        if not v.is_finite() or v <= 0:
            raise ValueError(msg.AMOUNT_NOT_POSITIVE)
        if v.as_tuple().exponent < -2:  # type: ignore[operator]
            raise ValueError(msg.AMOUNT_TWO_DECIMALS)
        if v >= Decimal("10000000000"):  # NUMERIC(12,2)
            raise ValueError(msg.AMOUNT_NOT_POSITIVE)
        return v


class SimulationContextRead(BaseModel):
    """What the simulation form shows before the user types (UC_RF_PRE_2, step 2)."""

    reconciled_balance: Decimal
    reconciliation_date: date
    safety_buffer: Decimal
    safe_to_spend: Decimal
    risk_level: RiskLevel
    horizon_start: date  # first date allowed for the expense (today)
    horizon_end: date  # last date allowed for the expense
    disclaimer: str = msg.DISCLAIMER


class SimulationRead(BaseModel):
    """Outcome of the simulation (UC_RF_PRE_2, step 7). Nothing is saved (RNF_AF_1)."""

    expense: SimulationRequest
    # Values of the projection WITH the expense
    minimum_balance: Decimal
    critical_date: date
    residual_safe_to_spend: Decimal
    risk_level: RiskLevel
    # Comparison with the current situation
    safe_to_spend_before: Decimal
    risk_level_before: RiskLevel
    # The two projections for the chart
    projection_with_expense: ProjectionRead
    projection_without_expense: ProjectionRead
    # 7.a2: highlight "Confronta alternative" when the outcome is Attenzione or Critico
    suggest_alternatives: bool
    disclaimer: str = msg.DISCLAIMER


PaymentMode = Literal["immediate", "postponed", "installments"]


class AlternativesRequest(SimulationRequest):
    """UC_RF_PRE_3, step 3: the simulated expense and the parameters of the modes to compare.

    The immediate mode is always compared; the postponed one when a date (or the next income)
    is given; the one in installments when the number of installments and the TAEG are given.
    """

    postponed_date: date | None = Field(default=None, description="Data di posticipo")
    postpone_to_next_income: bool = Field(
        default=False, description="Posticipa alla prossima entrata ricorrente"
    )
    installments: int | None = Field(default=None, description="Numero di rate mensili, 2-24")
    taeg: Decimal | None = Field(default=None, description="TAEG annuo in percentuale")

    @model_validator(mode="after")
    def _check_modes(self) -> "AlternativesRequest":
        # 4.a1: postponed date, number of installments or TAEG not valid
        if self.postponed_date is not None and self.postpone_to_next_income:
            raise ValueError(msg.POSTPONE_CHOICE_DOUBLE)
        if (self.installments is None) != (self.taeg is None):
            raise ValueError(msg.INSTALLMENT_PARAMS_INCOMPLETE)
        if self.installments is not None and not 2 <= self.installments <= 24:
            raise ValueError(msg.INSTALLMENTS_OUT_OF_RANGE)
        if self.taeg is not None and (not self.taeg.is_finite() or self.taeg < 0):
            raise ValueError(msg.TAEG_INVALID)
        return self

    @property
    def postponed(self) -> bool:
        return self.postponed_date is not None or self.postpone_to_next_income


class PaymentOptionRead(BaseModel):
    """One mode of payment simulated in memory (UC_RF_PRE_3, step 5)."""

    mode: PaymentMode
    payment_date: date  # date of the purchase, or of the first installment
    installments: int | None = None
    installment_amount: Decimal | None = None
    taeg: Decimal | None = None
    total_cost: Decimal
    minimum_balance: Decimal
    critical_date: date
    risk_level: RiskLevel
    active_installments_in_month: Decimal  # installments already active in that month
    projection: ProjectionRead


class AlternativesRead(BaseModel):
    """UC_RF_PRE_3, step 6: the modes side by side; nothing is saved (RNF_AF_1)."""

    expense: AlternativesRequest
    options: list[PaymentOptionRead]
    best_mode: PaymentMode  # the one with the highest Saldo Minimo
    disclaimer: str = msg.DISCLAIMER


class ApplyOptionRequest(AlternativesRequest):
    """UC_RF_PRE_3, steps 7-9: the mode chosen and confirmed by the user."""

    mode: PaymentMode
    name: str = Field(min_length=1, max_length=80, description="Nome della spesa")

    @model_validator(mode="after")
    def _mode_has_parameters(self) -> "ApplyOptionRequest":
        if (self.mode == "postponed" and not self.postponed) or (
            self.mode == "installments" and self.installments is None
        ):
            raise ValueError(msg.MODE_NOT_REQUESTED)
        return self


class AppliedOptionRead(BaseModel):
    """UC_RF_PRE_3, step 10: what has been saved."""

    mode: PaymentMode
    id_planned_transaction: int | None = None  # immediate or postponed
    id_recurring_rule: int | None = None  # installments
    payment_date: date
    amount: Decimal  # of the expense, or of each installment
