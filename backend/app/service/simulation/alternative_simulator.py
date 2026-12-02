"""AlternativeSimulator (SS6): compare the modes of payment of an expense, UC_RF_PRE_3.

Every mode is simulated in memory on the projection of the Cash Flow Engine (SS2), like the
What-if simulation, and nothing is saved until the user applies one (RNF_AF_1):

- immediate: the expense on the date of the simulation;
- postponed: the expense on a later date, or on the day of the next recurring income;
- installments: 2-24 monthly installments at the TAEG given by the user, the first on the date
  of the simulation.

All modes are evaluated on the same read of the data and on the same period, the user's
horizon, extended to the postponed date when it falls beyond (max 24 months), so their Saldo
Minimo can be compared; as in the scenario SC_RF_PRE_3, installments due after that period are
counted in the total cost, not in the projection. The mode with the highest Saldo Minimo is
highlighted.

Applying a mode saves a planned expense (origin 'alternative_simulator') or a recurring rule of
installments with an end date, through the services of SS3 (RF_CF_6).

Method names follow the SDD interface (4.6): compare_alternatives, evaluate_best_option,
apply_option.
"""

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.api.dto.planned_transaction.schema import PlannedTransactionCreate
from app.api.dto.simulation.schema import (
    AlternativesRead,
    AlternativesRequest,
    AppliedOptionRead,
    ApplyOptionRequest,
    PaymentMode,
    PaymentOptionRead,
)
from app.core.exceptions import ConflictError
from app.dao.cashflow.cashflow_dao import CashFlowDAO
from app.models.recurring_rule.recurring_rule_model import RecurringRule
from app.service.cashflow.cashflow_service import (
    CashFlowScenario,
    CashFlowService,
    HypotheticalExpense,
    HypotheticalRecurringRule,
)
from app.service.cashflow.recurrences import expand_occurrences
from app.service.planned_transaction.planned_transaction_service import (
    PlannedTransactionService,
)
from app.service.recurring_rule.recurring_rule_service import RecurringRuleService
from app.service.scheduler.occurrences import add_months
from app.service.simulation import messages as msg
from app.service.simulation.whatif_simulator import SimulationInputError, WhatIfSimulator

CENT = Decimal("0.01")
MAX_MONTHS_AHEAD = 24
MODE_ORDER: tuple[PaymentMode, ...] = ("immediate", "postponed", "installments")


def installment_amount(amount: Decimal, installments: int, taeg: Decimal) -> Decimal:
    """Constant monthly installment of a loan of `amount` at the annual rate `taeg` (%)."""
    if taeg == 0:
        return (amount / installments).quantize(CENT, rounding=ROUND_HALF_UP)
    monthly = (1 + taeg / 100) ** (Decimal(1) / 12) - 1
    rate = amount * monthly / (1 - (1 + monthly) ** -installments)
    return rate.quantize(CENT, rounding=ROUND_HALF_UP)


class AlternativeSimulator:
    def __init__(
        self,
        cashflow_dao: CashFlowDAO,
        whatif: WhatIfSimulator,
        planned: PlannedTransactionService,
        rules: RecurringRuleService,
    ):
        self.cashflow_dao = cashflow_dao
        self.cashflow = CashFlowService(cashflow_dao)
        self.whatif = whatif
        self.planned = planned
        self.rules = rules

    async def compare_alternatives(
        self, id_user: int, data: AlternativesRequest, today: date, *, check_category: bool = True
    ) -> AlternativesRead:
        """UC_RF_PRE_3, steps 4-6. The assistant (SS7) compares without a category
        (`check_category=False`): nothing is saved, so the category is not needed."""
        async with self.cashflow_dao.projection_reader() as reader:
            settings = await reader.get_projection_settings(id_user)
            if settings is None or await reader.get_reconciled_balance(id_user, today) is None:
                raise ConflictError(msg.SETUP_REQUIRED)

            # Step 4: the expense is validated as in the What-if simulation
            if check_category:
                await self.whatif.check_category(reader, id_user, data.id_category)
            self.whatif.check_date(data.expense_date, today, settings.horizon_days)
            dates = await self._payment_dates(reader, id_user, data, today)

            # Step 5: every mode on the same data and the same period
            horizon_end = today + timedelta(days=settings.horizon_days - 1)
            last_day = max(dates.values())
            extended_end = last_day if last_day > horizon_end else None

            options = []
            for mode, payment_date in dates.items():
                options.append(
                    await self._evaluate(
                        reader, id_user, data, mode, payment_date, today, extended_end
                    )
                )

        return AlternativesRead(
            expense=data, options=options, best_mode=self.evaluate_best_option(options)
        )

    @staticmethod
    def evaluate_best_option(options: list[PaymentOptionRead]) -> PaymentMode:
        """Step 6: the mode with the highest Saldo Minimo (the first one on a tie)."""
        best = max(options, key=lambda o: (o.minimum_balance, -MODE_ORDER.index(o.mode)))
        return best.mode

    async def apply_option(
        self, id_user: int, data: ApplyOptionRequest, today: date
    ) -> AppliedOptionRead:
        """Step 10: save the chosen mode. Only now is something written (RNF_AF_1)."""
        async with self.cashflow_dao.projection_reader() as reader:
            settings = await reader.get_projection_settings(id_user)
            if settings is None or await reader.get_reconciled_balance(id_user, today) is None:
                raise ConflictError(msg.SETUP_REQUIRED)
            await self.whatif.check_category(reader, id_user, data.id_category)
            self.whatif.check_date(data.expense_date, today, settings.horizon_days)
            payment_date = (await self._payment_dates(reader, id_user, data, today))[data.mode]

        if data.mode == "installments":
            assert data.installments is not None and data.taeg is not None
            amount = installment_amount(data.amount, data.installments, data.taeg)
            rule = await self.rules.create_installment_plan(
                id_user,
                id_category=data.id_category,
                name=msg.INSTALLMENT_NAME.format(name=data.name, n=data.installments),
                amount=amount,
                first_occurrence_date=payment_date,
                end_date=add_months(payment_date, data.installments - 1),
            )
            return AppliedOptionRead(
                mode=data.mode,
                id_recurring_rule=rule.id_recurring_rule,
                payment_date=payment_date,
                amount=amount,
            )

        planned = await self.planned.create(
            id_user,
            PlannedTransactionCreate(
                name=data.name,
                type="expense",
                amount=data.amount,
                id_category=data.id_category,
                planned_date=payment_date,
                description=msg.APPLIED_DESCRIPTION,
                origin="alternative_simulator",
            ),
        )
        return AppliedOptionRead(
            mode=data.mode,
            id_planned_transaction=planned.id_planned_transaction,
            payment_date=payment_date,
            amount=data.amount,
        )

    # -- helpers ----------------------------------------------------------------------------

    async def _payment_dates(
        self, reader: CashFlowDAO, id_user: int, data: AlternativesRequest, today: date
    ) -> dict[PaymentMode, date]:
        """Date of the purchase (or of the first installment) of every requested mode."""
        dates: dict[PaymentMode, date] = {"immediate": data.expense_date}
        if data.postpone_to_next_income:
            income_rules = await reader.get_income_rules(id_user, today)
            next_income = self.cashflow.get_next_income_date(income_rules, data.expense_date)
            if next_income is None:
                raise SimulationInputError(msg.NO_NEXT_INCOME)
            dates["postponed"] = next_income
        elif data.postponed_date is not None:
            if not data.expense_date < data.postponed_date <= add_months(today, MAX_MONTHS_AHEAD):
                raise SimulationInputError(msg.POSTPONED_DATE_INVALID)
            dates["postponed"] = data.postponed_date
        if data.installments is not None:
            dates["installments"] = data.expense_date
        return dates

    async def _evaluate(
        self,
        reader: CashFlowDAO,
        id_user: int,
        data: AlternativesRequest,
        mode: PaymentMode,
        payment_date: date,
        today: date,
        extended_end: date | None,
    ) -> PaymentOptionRead:
        scenario: CashFlowScenario
        installment = None
        total_cost = data.amount
        if mode == "installments":
            assert data.installments is not None and data.taeg is not None
            installment = installment_amount(data.amount, data.installments, data.taeg)
            total_cost = installment * data.installments
            scenario = HypotheticalRecurringRule(
                type="expense",
                amount=installment,
                frequency="monthly",
                first_occurrence_date=payment_date,
                end_date=add_months(payment_date, data.installments - 1),
            )
        else:
            scenario = HypotheticalExpense(expense_date=payment_date, amount=data.amount)

        result = await self.cashflow.calculate_cash_flow_result(
            id_user,
            today,
            scenario=scenario,
            reader=reader,
            last_installment_date=extended_end,
        )
        projection = result.projection
        return PaymentOptionRead(
            mode=mode,
            payment_date=payment_date,
            installments=data.installments if mode == "installments" else None,
            installment_amount=installment,
            taeg=data.taeg if mode == "installments" else None,
            total_cost=total_cost,
            minimum_balance=projection.minimum_balance,
            critical_date=projection.critical_date,
            risk_level=projection.risk_level,
            active_installments_in_month=self._active_installments(
                result.recurring_rules, payment_date
            ),
            projection=projection,
        )

    @staticmethod
    def _active_installments(rules: list[RecurringRule], day: date) -> Decimal:
        """Sum of the installments of existing plans due in the month of `day` (RF_PRE_3)."""
        month_start = day.replace(day=1)
        month_end = add_months(month_start, 1) - timedelta(days=1)
        total = Decimal("0.00")
        for rule in rules:
            if not rule.is_installment or rule.id_recurring_rule is None:
                continue  # the hypothetical plan of the simulation is not an existing one
            occurrences = expand_occurrences(
                first=rule.first_occurrence_date,
                frequency=rule.frequency,
                start=month_start,
                stop=month_end,
                end=rule.end_date,
            )
            total += rule.amount * len(occurrences)
        return total
