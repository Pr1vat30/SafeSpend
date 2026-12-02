"""WhatIfSimulator (SS6): simulation of a hypothetical expense, UC_RF_PRE_2.

The simulator never writes to the database (RNF_AF_1): it builds an in-memory scenario, asks the
Cash Flow Engine (SS2) for the projection with and without the expense, and discards the
scenario when it returns. Both projections are computed on the same consistent read of the data
(one `projection_reader`), so they differ only by the hypothetical expense.

Method names follow the SDD interface (§4.6): create_scenario, evaluate_scenario,
discard_scenario; `submit_simulation` runs the whole use case.
"""

from datetime import date, timedelta

from app.api.dto.cashflow.schema import ProjectionRead
from app.api.dto.simulation.schema import SimulationContextRead, SimulationRead, SimulationRequest
from app.core.exceptions import AppException, ConflictError, NotFoundError
from app.dao.cashflow.cashflow_dao import CashFlowDAO
from app.dao.simulation.simulation_dao import SimulationDAO
from app.service.cashflow.cashflow_service import (
    CashFlowService,
    HypotheticalExpense,
    HypotheticalRecurringRule,
    RecurringAmountChange,
)
from app.service.simulation import messages as msg


class SimulationInputError(AppException):
    """Invalid input that depends on the user's data (e.g. date beyond the horizon)."""

    status_code = 422


class WhatIfSimulator:
    def __init__(self, cashflow_dao: CashFlowDAO, simulation_dao: SimulationDAO):
        self.cashflow_dao = cashflow_dao
        self.simulation_dao = simulation_dao
        self.cashflow = CashFlowService(cashflow_dao)

    async def get_context(self, id_user: int, today: date) -> SimulationContextRead:
        """UC_RF_PRE_2, step 2: reconciled balance, STS, Safety Buffer and the dates allowed."""
        async with self.cashflow_dao.projection_reader() as reader:
            reconciled = await reader.get_reconciled_balance(id_user, today)
            settings = await reader.get_projection_settings(id_user)
            if reconciled is None or settings is None:
                raise ConflictError(msg.SETUP_REQUIRED)
            current = await self.cashflow.calculate_cash_flow_result(id_user, today, reader=reader)

        return SimulationContextRead(
            reconciled_balance=reconciled.amount,
            reconciliation_date=reconciled.reconciliation_date,
            safety_buffer=current.safety_buffer,
            safe_to_spend=current.projection.safe_to_spend,
            risk_level=current.projection.risk_level,
            horizon_start=today,
            horizon_end=self._horizon_end(today, settings.horizon_days),
        )

    async def submit_simulation(
        self, id_user: int, data: SimulationRequest, today: date
    ) -> SimulationRead:
        """UC_RF_PRE_2, steps 4–7."""
        async with self.cashflow_dao.projection_reader() as reader:
            settings = await reader.get_projection_settings(id_user)
            if settings is None or await reader.get_reconciled_balance(id_user, today) is None:
                raise ConflictError(msg.SETUP_REQUIRED)

            # Step 4: validate and build the scenario in memory
            await self.check_category(reader, id_user, data.id_category)
            self.check_date(data.expense_date, today, settings.horizon_days)
            scenario = self.create_scenario(data)

            # Steps 5–6: projection without and with the expense, on the same data
            without_expense = await self.evaluate_scenario(id_user, today, None, reader)
            with_expense = await self.evaluate_scenario(id_user, today, scenario, reader)

        self.discard_scenario(scenario)  # step 9: nothing to persist or clean up

        # Step 7 (and 7.a1–7.a2): outcome of the projection with the expense
        return SimulationRead(
            expense=data,
            minimum_balance=with_expense.minimum_balance,
            critical_date=with_expense.critical_date,
            residual_safe_to_spend=with_expense.safe_to_spend,
            risk_level=with_expense.risk_level,
            safe_to_spend_before=without_expense.safe_to_spend,
            risk_level_before=without_expense.risk_level,
            projection_with_expense=with_expense,
            projection_without_expense=without_expense,
            suggest_alternatives=with_expense.risk_level != "Sostenibile",
        )

    async def evaluate_rule_impact(
        self,
        id_user: int,
        today: date,
        scenario: HypotheticalRecurringRule | RecurringAmountChange,
    ) -> tuple[ProjectionRead, ProjectionRead]:
        """Projection without and with a new recurring rule, or a new amount of an existing one,
        on the same data: the preview of SS3 before saving (RF_CF_2, SDD 4.3 previewImpact).
        Nothing is saved (RNF_AF_1)."""
        async with self.cashflow_dao.projection_reader() as reader:
            if await reader.get_reconciled_balance(id_user, today) is None:
                raise ConflictError(msg.SETUP_REQUIRED)
            before = await self.evaluate_scenario(id_user, today, None, reader)
            after = await self.evaluate_scenario(id_user, today, scenario, reader)
        return before, after

    @staticmethod
    def create_scenario(data: SimulationRequest) -> HypotheticalExpense:
        """In-memory scenario: never saved (RNF_AF_1)."""
        return HypotheticalExpense(expense_date=data.expense_date, amount=data.amount)

    async def evaluate_scenario(
        self,
        id_user: int,
        today: date,
        scenario: HypotheticalExpense | HypotheticalRecurringRule | RecurringAmountChange | None,
        reader: CashFlowDAO,
    ) -> ProjectionRead:
        """Projection, Saldo Minimo, Data Critica, STS and risk level (RF_CF_1, RF_PRE_4)."""
        result = await self.cashflow.calculate_cash_flow_result(
            id_user, today, scenario=scenario, reader=reader
        )
        return result.projection

    @staticmethod
    def discard_scenario(scenario: HypotheticalExpense) -> None:
        """The scenario lives only in memory: once the request ends it is gone."""
        del scenario

    async def check_category(self, reader: CashFlowDAO, id_user: int, id_category: int) -> None:
        dao = SimulationDAO(reader.db)  # same consistent read as the projection
        if not await dao.is_usable_expense_category(id_user, id_category):
            raise NotFoundError(msg.CATEGORY_NOT_FOUND)

    @classmethod
    def check_date(cls, expense_date: date, today: date, horizon_days: int) -> None:
        # 4.b1: date before today or after the end of the horizon
        if not today <= expense_date <= cls._horizon_end(today, horizon_days):
            raise SimulationInputError(msg.DATE_OUT_OF_HORIZON)

    @staticmethod
    def _horizon_end(today: date, horizon_days: int) -> date:
        """Same convention as the Cash Flow Engine: today is the first day of the horizon."""
        return today + timedelta(days=horizon_days - 1)
