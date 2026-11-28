"""Port between the assistant and the deterministic engines (RF_CF_4, RF_PRE_2, RF_PRE_3).

The assistant never computes balances, STS or risk: it reads them from the Cash Flow Engine
(SS2) and the simulators (SS6) through `FinancialData`. The only derived value is
`buffer_shortfall` (Safety Buffer − Saldo Minimo, never negative), needed by SC_RF_PRE_5
("intaccherebbe il Safety Buffer di 120 €"): it is computed here, in code, never by the model.

`PendingFinancialData` is the provisional implementation used until the engines are on `main`
(Cash Flow Engine PR #39, alternatives PR #37): every function reports that data is not
available yet, and the assistant says so instead of inventing values.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Literal, Protocol

RiskLevel = Literal["Sostenibile", "Attenzione", "Critico"]
AlternativeMode = Literal["immediate", "postponed", "installments"]

ZERO = Decimal("0.00")


def shortfall(safety_buffer: Decimal, minimum_balance: Decimal) -> Decimal:
    return max(ZERO, safety_buffer - minimum_balance)


@dataclass(frozen=True, slots=True)
class ProjectionSummary:
    """Aggregated values of one projection (RF_CF_4, RF_PRE_4)."""

    minimum_balance: Decimal
    critical_date: date
    safe_to_spend: Decimal
    risk_level: RiskLevel


@dataclass(frozen=True, slots=True)
class FinancialSituation:
    """Current situation of the user (RF_CF_4): only aggregated values (RNF_PV_1)."""

    as_of: date
    balance_today: Decimal
    projection: ProjectionSummary
    daily_safe_to_spend: Decimal
    safety_buffer: Decimal
    horizon_end_date: date
    next_income_date: date | None
    upcoming_outflows_total: Decimal
    category_totals: dict[str, Decimal] = field(default_factory=dict)

    @property
    def buffer_shortfall(self) -> Decimal:
        return shortfall(self.safety_buffer, self.projection.minimum_balance)


@dataclass(frozen=True, slots=True)
class ExpenseSimulation:
    """Projection with and without a hypothetical expense (RF_PRE_2), computed in memory."""

    amount: Decimal
    expense_date: date
    before: ProjectionSummary
    after: ProjectionSummary
    safety_buffer: Decimal
    next_income_date: date | None

    @property
    def buffer_shortfall(self) -> Decimal:
        return shortfall(self.safety_buffer, self.after.minimum_balance)


@dataclass(frozen=True, slots=True)
class AlternativesRequest:
    """Same expense in up to three modes (RF_PRE_3)."""

    amount: Decimal
    postponed_date: date | None = None  # None: next recurring income
    installments: int | None = None  # 2–24 monthly instalments
    taeg: Decimal | None = None  # annual percentage given by the user


@dataclass(frozen=True, slots=True)
class AlternativeOutcome:
    mode: AlternativeMode
    purchase_date: date
    projection: ProjectionSummary
    total_cost: Decimal
    active_installments_month_sum: Decimal
    monthly_installment: Decimal | None = None
    installments: int | None = None  # only for the "installments" mode
    taeg: Decimal | None = None


@dataclass(frozen=True, slots=True)
class AlternativesComparison:
    """RF_PRE_3: the mode with the highest Saldo Minimo is highlighted, never recommended."""

    amount: Decimal
    outcomes: tuple[AlternativeOutcome, ...]

    @property
    def highest_minimum_mode(self) -> AlternativeMode:
        return max(self.outcomes, key=lambda o: o.projection.minimum_balance).mode


class FinancialDataUnavailableError(Exception):
    """The engine needed by a function is not available yet (or the user has no setup)."""


class FinancialData(Protocol):
    async def situation(self, id_user: int, today: date) -> FinancialSituation: ...

    async def simulate_expense(
        self, id_user: int, today: date, amount: Decimal, expense_date: date
    ) -> ExpenseSimulation: ...

    async def compare_alternatives(
        self, id_user: int, today: date, request: AlternativesRequest
    ) -> AlternativesComparison: ...


class PendingFinancialData:
    """Provisional implementation until PR #39 and #37 are merged."""

    async def situation(self, id_user: int, today: date) -> FinancialSituation:
        raise FinancialDataUnavailableError("Cash Flow Engine non ancora disponibile")

    async def simulate_expense(
        self, id_user: int, today: date, amount: Decimal, expense_date: date
    ) -> ExpenseSimulation:
        raise FinancialDataUnavailableError("What-if Simulator non ancora disponibile")

    async def compare_alternatives(
        self, id_user: int, today: date, request: AlternativesRequest
    ) -> AlternativesComparison:
        raise FinancialDataUnavailableError("Alternative Simulator non ancora disponibile")
