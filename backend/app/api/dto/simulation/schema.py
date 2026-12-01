"""DTOs of SS6: What-if simulation of a hypothetical expense (RF_PRE_2, RF_PRE_4)."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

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
