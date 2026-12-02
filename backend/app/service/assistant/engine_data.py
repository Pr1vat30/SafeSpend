"""`FinancialData` over the deterministic engines (RF_CF_4, RF_PRE_2): the assistant's data.

- situation: Cash Flow Engine of SS2 (`CashFlowService.calculate_cash_flow_result`);
- expense simulation: What-if Simulator of SS6 (`WhatIfSimulator.evaluate_scenario`, SDD §4.6),
  with and without the expense on the same consistent read of the data, as in UC_RF_PRE_2;
- alternatives (RF_PRE_3): not connected. The Alternative Simulator of SS6 does not use the
  projection yet (no Saldo Minimo, Data Critica or risk level per mode), so the assistant says
  that the comparison is not available instead of showing values that do not come from the
  engine (RNF_AF_5).

Nothing is computed here: every value is read from the engines, and the total of the expected
outflows is built with the engine's own `build_daily_changes`, so it matches the projection.
"""

from datetime import date
from decimal import Decimal

from app.api.dto.cashflow.schema import ProjectionRead
from app.dao.cashflow.cashflow_dao import CashFlowDAO
from app.service.assistant.financial_data import (
    AlternativesComparison,
    AlternativesRequest,
    ExpenseSimulation,
    FinancialDataUnavailableError,
    FinancialSituation,
    ProjectionSummary,
)
from app.service.cashflow.cashflow_service import (
    CashFlowResult,
    CashFlowService,
    HypotheticalExpense,
)
from app.service.simulation.whatif_simulator import WhatIfSimulator

ZERO = Decimal("0.00")


def _summary(projection: ProjectionRead) -> ProjectionSummary:
    return ProjectionSummary(
        minimum_balance=projection.minimum_balance,
        critical_date=projection.critical_date,
        safe_to_spend=projection.safe_to_spend,
        risk_level=projection.risk_level,
    )


def _outflows_total(result: CashFlowResult, today: date) -> Decimal:
    """Expenses and goal allocations still to come in the horizon (planned movements and
    recurring occurrences not yet registered), as the engine counts them in the projection."""
    end = result.projection.daily_balances[-1].date
    changes = CashFlowService.build_daily_changes(
        [m for m in result.planned_movements if m.type != "income"],
        [r for r in result.recurring_rules if r.type != "income"],
        today,
        end,
    )
    return -sum(changes.values(), ZERO)


class EngineFinancialData:
    def __init__(
        self, cashflow_dao: CashFlowDAO, cashflow: CashFlowService, simulator: WhatIfSimulator
    ):
        self.cashflow_dao = cashflow_dao
        self.cashflow = cashflow
        self.simulator = simulator

    async def situation(self, id_user: int, today: date) -> FinancialSituation:
        """Current projection of the user (RF_CF_1, RF_CF_4, RF_PRE_4)."""
        async with self.cashflow_dao.projection_reader() as reader:
            result = await self.cashflow.calculate_cash_flow_result(id_user, today, reader=reader)
            income_rules = await reader.get_income_rules(id_user, today)

        projection = result.projection
        return FinancialSituation(
            as_of=today,
            balance_today=projection.daily_balances[0].balance,
            projection=_summary(projection),
            daily_safe_to_spend=projection.daily_safe_to_spend,
            safety_buffer=result.safety_buffer,
            horizon_end_date=projection.daily_balances[-1].date,
            next_income_date=CashFlowService.get_next_income_date(income_rules, today),
            upcoming_outflows_total=_outflows_total(result, today),
        )

    async def simulate_expense(
        self, id_user: int, today: date, amount: Decimal, expense_date: date
    ) -> ExpenseSimulation:
        """What-if simulation in memory (RF_PRE_2, RNF_AF_1). The engine rejects an amount not
        greater than zero or a date outside the horizon with a `ValueError`, and a missing
        profile or initial balance with a `ConflictError`: the tools pass both to the model."""
        async with self.cashflow_dao.projection_reader() as reader:
            before = await self.simulator.evaluate_scenario(id_user, today, None, reader)
            scenario = HypotheticalExpense(expense_date=expense_date, amount=amount)
            after = await self.simulator.evaluate_scenario(id_user, today, scenario, reader)
            settings = await reader.get_projection_settings(id_user)
            income_rules = await reader.get_income_rules(id_user, today)
        self.simulator.discard_scenario(scenario)

        return ExpenseSimulation(
            amount=amount,
            expense_date=expense_date,
            before=_summary(before),
            after=_summary(after),
            safety_buffer=settings.safety_buffer,
            next_income_date=CashFlowService.get_next_income_date(income_rules, today),
        )

    async def compare_alternatives(
        self, id_user: int, today: date, request: AlternativesRequest
    ) -> AlternativesComparison:
        raise FinancialDataUnavailableError("Alternative Simulator non allineato a RF_PRE_3")
