"""GoalService (SS5, Gestione Obiettivi): savings goals and their accruals (RF_OBI_1, RF_OBI_2).

Every accrual is a recurring 'saving' rule linked to the goal, owned by SS3: this service
creates, changes and deletes it only through RecurringRuleService (SDD 3.1, modules do not use
each other's DAOs for writing). Before saving, the accrual is simulated on the projection of
SS2 (RF_OBI_1): if the risk level becomes Attenzione or Critico the user must confirm.
"""

import math
from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from app.api.dto.goal.schema import (
    GoalContributionRequest,
    GoalCreate,
    GoalExtendDeadline,
    GoalList,
    GoalRead,
    GoalUpdate,
)
from app.core.exceptions import AppException, ConflictError, NotFoundError
from app.dao.cashflow.cashflow_dao import CashFlowDAO
from app.dao.goal.goal_dao import GoalDAO
from app.dao.transaction.category_dao import CategoryDAO
from app.dao.transaction.transaction_dao import TransactionDAO
from app.models.goal.goal_model import Goal
from app.service.cashflow.cashflow_service import (
    CashFlowScenario,
    CashFlowService,
    HypotheticalRecurringRule,
    RecurringAmountChange,
)
from app.service.goal import messages as msg
from app.service.recurring_rule.recurring_rule_service import RecurringRuleService

ZERO = Decimal("0.00")
RISKY_LEVELS = ("Attenzione", "Critico")
SAVING_CATEGORY = ("Altro", "expense")  # default category of the accrual transactions


def rome_today() -> date:
    """Today's date in Europe/Rome, the reference time zone of the system (RNF_AF_6)."""
    return datetime.now(ZoneInfo("Europe/Rome")).date()


class GoalInputError(AppException):
    status_code = 422


class GoalService:
    def __init__(
        self,
        goal_dao: GoalDAO,
        rules: RecurringRuleService,
        category_dao: CategoryDAO,
        transaction_dao: TransactionDAO,
        cashflow_dao: CashFlowDAO,
        today: Callable[[], date] = rome_today,
    ):
        self.goal_dao = goal_dao
        self.rules = rules
        self.category_dao = category_dao
        self.transaction_dao = transaction_dao
        self.cashflow = CashFlowService(cashflow_dao)
        self._today = today

    # -- RF_OBI_2: progress ---------------------------------------------------------------

    async def list_goals(self, user_id: int) -> GoalList:
        today = self._today()
        goals = await self.goal_dao.get_all_by_user(user_id)
        items = [await self._read(goal, today) for goal in goals]
        return GoalList(
            goals=items,
            total_saved=sum((g.saved_amount for g in items), ZERO),
            total_target=sum((g.target_amount for g in items), ZERO),
        )

    async def calculate_progress(self, user_id: int, goal_id: int) -> GoalRead:
        """SDD 4.5 calculateProgress: saved amount, percentage and estimated completion date."""
        return await self._read(await self._get_goal(user_id, goal_id), self._today())

    async def check_goal_status(self, today: date | None = None) -> int:
        """SDD 4.5 checkGoalStatus, run daily by the Scheduler (RF_OBI_2, RNF_AF_6).

        A goal whose saved amount reaches the target is completed and its accruals stop; a goal
        whose deadline has passed without reaching it expires and its accruals are suspended
        until the user extends the deadline. Idempotent. Returns the number of goals changed.
        """
        today = today or self._today()
        changed = 0
        for goal in await self.goal_dao.list_active():
            saved = await self.goal_dao.get_saved_amount(goal.id_goal, goal.id_user)
            if saved >= goal.target_amount:
                goal.status, rule_status = "completed", "terminated"
            elif goal.deadline < today:
                goal.status, rule_status = "expired", "suspended"
            else:
                continue
            await self.rules.update_goal_accrual(goal.id_user, goal.id_goal, status=rule_status)
            await self.goal_dao.update(goal)
            changed += 1
        return changed

    # -- RF_OBI_1: create, update, delete -------------------------------------------------

    async def save_goal(self, user_id: int, payload: GoalCreate) -> GoalRead:
        """SDD 4.5 saveGoal for a new goal: simulate the accrual, then save goal and rule."""
        today = self._today()
        if payload.deadline <= today:
            raise GoalInputError(msg.DEADLINE_NOT_FUTURE)
        await self._check_risk(
            user_id,
            today,
            HypotheticalRecurringRule(
                type="saving",
                amount=payload.installment_amount,
                frequency=payload.installment_frequency,
                first_occurrence_date=today,
                end_date=payload.deadline,
            ),
            payload.confirm_risk,
        )

        goal = await self.goal_dao.create(
            Goal(
                id_user=user_id,
                name=payload.name,
                target_amount=payload.target_amount,
                deadline=payload.deadline,
                installment_frequency=payload.installment_frequency,
                installment_amount=payload.installment_amount,
                status="active",
            )
        )
        await self.rules.create_goal_accrual(
            user_id,
            id_goal=goal.id_goal,
            id_category=await self._saving_category_id(user_id),
            name=msg.ACCRUAL_NAME.format(name=goal.name),
            amount=goal.installment_amount,
            frequency=goal.installment_frequency,
            first_occurrence_date=today,
            end_date=goal.deadline,
        )
        return await self._read(goal, today)

    async def update_goal(self, user_id: int, goal_id: int, payload: GoalUpdate) -> GoalRead:
        """SDD 4.5 saveGoal for an existing goal; the linked rule follows the goal."""
        today = self._today()
        goal = await self._get_goal(user_id, goal_id)
        changes = payload.model_dump(exclude_unset=True, exclude={"confirm_risk"})

        amount = changes.get("installment_amount", goal.installment_amount)
        target = changes.get("target_amount", goal.target_amount)
        frequency = changes.get("installment_frequency", goal.installment_frequency)
        deadline = changes.get("deadline", goal.deadline)
        if amount > target:
            raise GoalInputError(msg.INSTALLMENT_ABOVE_TARGET)
        if "deadline" in changes and deadline <= today:
            raise GoalInputError(msg.DEADLINE_NOT_FUTURE)

        if {"installment_amount", "installment_frequency", "deadline"} & changes.keys():
            rule = await self.rules.get_goal_accrual(user_id, goal_id)
            scenario: CashFlowScenario
            if rule is not None and frequency == rule.frequency and deadline == rule.end_date:
                scenario = RecurringAmountChange(rule.id_recurring_rule, amount)
            else:
                scenario = HypotheticalRecurringRule(
                    type="saving",
                    amount=amount,
                    frequency=frequency,
                    first_occurrence_date=today,
                    end_date=deadline,
                )
            await self._check_risk(user_id, today, scenario, payload.confirm_risk)

        for field, value in changes.items():
            setattr(goal, field, value)
        saved = await self.goal_dao.get_saved_amount(goal.id_goal, user_id)
        if saved >= goal.target_amount:
            goal.status = "completed"
        elif goal.status == "expired" and goal.deadline > today:
            goal.status = "active"

        await self.rules.update_goal_accrual(
            user_id,
            goal_id,
            name=msg.ACCRUAL_NAME.format(name=goal.name),
            amount=goal.installment_amount,
            frequency=goal.installment_frequency,
            end_date=goal.deadline,
            status=self._rule_status(goal.status),
        )
        return await self._read(await self.goal_dao.update(goal), today)

    async def extend_deadline(
        self, user_id: int, goal_id: int, payload: GoalExtendDeadline
    ) -> GoalRead:
        """RF_OBI_2: after the deadline has passed, the user may extend it."""
        today = self._today()
        goal = await self._get_goal(user_id, goal_id)
        if payload.new_deadline <= max(goal.deadline, today):
            raise ConflictError(msg.NEW_DEADLINE_NOT_LATER)

        goal.deadline = payload.new_deadline
        if await self.goal_dao.get_saved_amount(goal.id_goal, user_id) < goal.target_amount:
            goal.status = "active"
        await self.rules.update_goal_accrual(
            user_id,
            goal_id,
            end_date=payload.new_deadline,
            status=self._rule_status(goal.status),
        )
        return await self._read(await self.goal_dao.update(goal), today)

    async def delete_goal(self, user_id: int, goal_id: int) -> None:
        """SDD 4.5 deleteGoal: the accrual rule goes with the goal; registered accruals stay."""
        goal = await self._get_goal(user_id, goal_id)
        await self.rules.delete_goal_accrual(user_id, goal_id)
        await self.goal_dao.delete(goal)

    async def add_contribution(
        self, user_id: int, goal_id: int, payload: GoalContributionRequest
    ) -> GoalRead:
        """Manual contribution to a goal, outside the scheduled accruals.

        Not described in the RAD (RF_OBI_1–2 only): kept until the PMs decide whether to add it
        to the requirements or remove it.
        """
        today = self._today()
        goal = await self._get_goal(user_id, goal_id)
        rule = await self.rules.get_goal_accrual(user_id, goal_id)
        if rule is None:
            rule = await self.rules.create_goal_accrual(
                user_id,
                id_goal=goal.id_goal,
                id_category=await self._saving_category_id(user_id),
                name=msg.ACCRUAL_NAME.format(name=goal.name),
                amount=goal.installment_amount,
                frequency=goal.installment_frequency,
                first_occurrence_date=today,
                end_date=goal.deadline,
            )

        await self.transaction_dao.create(
            id_user=user_id,
            id_category=rule.id_category,
            id_recurring_rule=rule.id_recurring_rule,
            description=msg.ACCRUAL_NAME.format(name=goal.name),
            type="expense",
            amount=payload.amount,
            transaction_date=today,
            occurrence_date=today,
            origin="recurring",
        )

        if await self.goal_dao.get_saved_amount(goal.id_goal, user_id) >= goal.target_amount:
            goal.status = "completed"
            await self.rules.update_goal_accrual(user_id, goal_id, status="terminated")
        return await self._read(await self.goal_dao.update(goal), today)

    # -- helpers ----------------------------------------------------------------------------

    async def _get_goal(self, user_id: int, goal_id: int) -> Goal:
        goal = await self.goal_dao.get_by_id(goal_id, user_id)
        if goal is None:
            # Also returned for goals of other users, so their existence is not revealed.
            raise NotFoundError(msg.GOAL_NOT_FOUND)
        return goal

    async def _saving_category_id(self, user_id: int) -> int:
        default = await self.category_dao.get_default(*SAVING_CATEGORY)
        if default is not None:
            return default.id_category
        for category in await self.category_dao.list_visible(user_id):
            if category.type in ("expense", "both"):
                return category.id_category
        raise NotFoundError(msg.NO_SAVING_CATEGORY)

    async def _check_risk(
        self, user_id: int, today: date, scenario: CashFlowScenario, confirmed: bool
    ) -> None:
        """RF_OBI_1: simulate the accrual (RF_PRE_2); a risky outcome needs the confirmation.

        Without a reconciled balance there is no projection: the goal is saved without the
        check, as the dashboard already asks for the initial balance.
        """
        if confirmed:
            return
        try:
            projection = await self.cashflow.calculate_cash_flow(user_id, today, scenario=scenario)
        except ConflictError:
            return
        if projection.risk_level in RISKY_LEVELS:
            raise ConflictError(msg.RISKY_ACCRUAL.format(level=projection.risk_level))

    @staticmethod
    def _rule_status(goal_status: str) -> str:
        return {"completed": "terminated", "active": "active"}.get(goal_status, "suspended")

    async def _read(self, goal: Goal, today: date) -> GoalRead:
        saved = await self.goal_dao.get_saved_amount(goal.id_goal, goal.id_user)
        rule = await self.rules.get_goal_accrual(goal.id_user, goal.id_goal)
        remaining = max(goal.target_amount - saved, ZERO)
        progress = (
            min(float(saved / goal.target_amount * 100), 100.0) if goal.target_amount else 100.0
        )

        estimated: date | None = None
        if remaining == ZERO:
            estimated = today
        elif goal.installment_amount > ZERO and goal.status == "active":
            periods = math.ceil(remaining / goal.installment_amount)
            estimated = today + timedelta(
                days=periods * (7 if goal.installment_frequency == "weekly" else 30)
            )

        overdue = goal.deadline < today and remaining > ZERO
        status = "expired" if overdue and goal.status == "active" else goal.status
        return GoalRead(
            id_goal=goal.id_goal,
            name=goal.name,
            target_amount=goal.target_amount,
            saved_amount=saved,
            remaining_amount=remaining,
            installment_frequency=goal.installment_frequency,  # type: ignore[arg-type]
            installment_amount=goal.installment_amount,
            deadline=goal.deadline,
            status=status,  # type: ignore[arg-type]
            progress_percentage=round(progress, 2),
            estimated_completion_date=estimated,
            is_overdue=overdue,
            id_recurring_rule=rule.id_recurring_rule if rule is not None else None,
            created_at=goal.created_at,
        )
