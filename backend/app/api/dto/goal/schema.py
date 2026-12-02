"""DTOs of SS5, Gestione Obiettivi: savings goals and their progress (RF_OBI_1, RF_OBI_2)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.service.goal import messages as msg

GoalStatus = Literal["active", "completed", "suspended", "expired"]
GoalFrequency = Literal["weekly", "monthly"]
Money = Decimal


def _not_blank(value: str | None) -> str | None:
    if value is None:
        return None
    if not value.strip():
        raise ValueError(msg.NAME_BLANK)
    return value.strip()


class GoalCreate(BaseModel):
    """New goal (RF_OBI_1). The accrual becomes a recurring 'saving' rule linked to the goal."""

    name: str = Field(min_length=1, max_length=100, description="Nome dell'obiettivo")
    target_amount: Money = Field(gt=0, max_digits=12, decimal_places=2)
    installment_frequency: GoalFrequency = "monthly"
    installment_amount: Money = Field(gt=0, max_digits=12, decimal_places=2)
    deadline: date = Field(description="Scadenza, successiva a oggi")
    confirm_risk: bool = Field(
        default=False,
        description="True dopo che l'utente ha confermato un accantonamento a rischio (409)",
    )

    _name = field_validator("name")(_not_blank)

    @model_validator(mode="after")
    def _installment_not_above_target(self) -> "GoalCreate":
        if self.installment_amount > self.target_amount:
            raise ValueError(msg.INSTALLMENT_ABOVE_TARGET)
        return self


class GoalUpdate(BaseModel):
    """Changes to a goal (RF_OBI_1): send only the fields to change."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    target_amount: Money | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    installment_frequency: GoalFrequency | None = None
    installment_amount: Money | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    deadline: date | None = None
    status: Literal["active", "suspended"] | None = None
    confirm_risk: bool = False

    _name = field_validator("name")(_not_blank)


class GoalExtendDeadline(BaseModel):
    """RF_OBI_2: new deadline of an expired goal."""

    new_deadline: date


class GoalContributionRequest(BaseModel):
    amount: Money = Field(gt=0, max_digits=12, decimal_places=2)


class GoalRead(BaseModel):
    """A goal with its progress (RF_OBI_2)."""

    id_goal: int
    name: str
    target_amount: Decimal
    saved_amount: Decimal
    remaining_amount: Decimal
    installment_frequency: GoalFrequency
    installment_amount: Decimal
    deadline: date
    status: GoalStatus
    progress_percentage: float = Field(ge=0.0, le=100.0)
    estimated_completion_date: date | None = None
    is_overdue: bool = False
    id_recurring_rule: int | None = None
    created_at: datetime | None = None


class GoalList(BaseModel):
    goals: list[GoalRead]
    total_saved: Decimal
    total_target: Decimal
