"""Business logic of the recurring rules (RF_CF_2, UC_RF_CF_2).

Raises exceptions from `app.core.exceptions`, never `HTTPException`.
"""

from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal
from typing import Protocol

from app.api.dto.cashflow.schema import ProjectionRead
from app.api.dto.recurring_rule.schema import (
    RecurringRuleCreate,
    RecurringRuleUpdate,
    RulePreviewRead,
)
from app.core.clock import today_rome
from app.core.exceptions import AppException, ConflictError, NotFoundError
from app.dao.recurring_rule.recurring_rule_dao import RecurringRuleDAO
from app.models.recurring_rule.recurring_rule_model import RecurringRule
from app.service.cashflow.cashflow_service import HypotheticalRecurringRule, RecurringAmountChange
from app.service.recurring_rule import messages as msg
from app.service.scheduler.occurrences import occurrences_between

# Which category types may be used by a rule of each type.
_ALLOWED_CATEGORY_TYPES = {"income": {"income", "both"}, "expense": {"expense", "both"}}


class ImpactSimulator(Protocol):
    """SS6 (What-if Simulator) as seen by SS3: projection without and with a rule."""

    async def evaluate_rule_impact(
        self, id_user: int, today: date, scenario: HypotheticalRecurringRule | RecurringAmountChange
    ) -> tuple[ProjectionRead, ProjectionRead]: ...


class RecurringRuleService:
    def __init__(
        self,
        dao: RecurringRuleDAO,
        today: Callable[[], date] = today_rome,
        simulator: ImpactSimulator | None = None,
    ):
        self.dao = dao
        self._today = today
        self.simulator = simulator

    async def preview_impact(
        self,
        user_id: int,
        data: RecurringRuleCreate | None = None,
        *,
        rule_id: int | None = None,
        amount: Decimal | None = None,
    ) -> RulePreviewRead:
        """SDD 4.3 previewImpact (RF_CF_2): STS and risk before and after a new rule (`data`) or
        a new amount of an existing one (`rule_id`, `amount`), simulated in memory by SS6. The
        same checks as the save run first, so the preview never shows an impossible rule."""
        assert self.simulator is not None, "preview_impact needs the What-if Simulator (SS6)"
        scenario: HypotheticalRecurringRule | RecurringAmountChange
        if data is not None:
            await self._check_category(user_id, data.id_category, data.type)
            self._check_first_date(data.first_occurrence_date)
            self._check_end_date(data.first_occurrence_date, data.end_date)
            scenario = HypotheticalRecurringRule(
                type=data.type,
                amount=data.amount,
                frequency=data.frequency,
                first_occurrence_date=data.first_occurrence_date,
                end_date=data.end_date,
            )
        else:
            assert rule_id is not None and amount is not None
            rule = await self._get_editable(user_id, rule_id)
            scenario = RecurringAmountChange(rule.id_recurring_rule, amount)

        before, after = await self.simulator.evaluate_rule_impact(user_id, self._today(), scenario)
        return RulePreviewRead(
            safe_to_spend_before=before.safe_to_spend,
            risk_level_before=before.risk_level,
            safe_to_spend_after=after.safe_to_spend,
            risk_level_after=after.risk_level,
            minimum_balance_after=after.minimum_balance,
            critical_date_after=after.critical_date,
            needs_confirmation=after.risk_level in ("Attenzione", "Critico"),
        )

    async def create(self, user_id: int, data: RecurringRuleCreate) -> RecurringRule:
        await self._check_category(user_id, data.id_category, data.type)
        self._check_first_date(data.first_occurrence_date)
        self._check_end_date(data.first_occurrence_date, data.end_date)
        rule = RecurringRule(id_user=user_id, **data.model_dump())
        return await self.dao.add(rule)

    async def list_for_user(self, user_id: int, status: str | None = None):
        return await self.dao.list_by_user(user_id, status)

    async def get(self, user_id: int, rule_id: int) -> RecurringRule:
        rule = await self.dao.get_by_id_for_user(rule_id, user_id)
        if rule is None:
            # Also returned for rules of other users, so their existence is not revealed.
            raise NotFoundError(msg.RULE_NOT_FOUND)
        return rule

    async def update(self, user_id: int, rule_id: int, data: RecurringRuleUpdate) -> RecurringRule:
        rule = await self._get_editable(user_id, rule_id)
        changes = data.model_dump(exclude_unset=True)

        # Changes apply only to future occurrences: what was already registered stays as is.
        if (
            rule.last_processed_occurrence_date is not None
            and {
                "type",
                "frequency",
                "first_occurrence_date",
            }
            & changes.keys()
        ):
            raise ConflictError(msg.SCHEDULE_LOCKED)

        new_type = changes.get("type", rule.type)
        new_category = changes.get("id_category", rule.id_category)
        if "type" in changes or "id_category" in changes:
            await self._check_category(user_id, new_category, new_type)

        new_first = changes.get("first_occurrence_date", rule.first_occurrence_date)
        if "first_occurrence_date" in changes:
            self._check_first_date(new_first)
        self._check_end_date(new_first, changes.get("end_date", rule.end_date))

        for field, value in changes.items():
            setattr(rule, field, value)
        return await self.dao.save(rule)

    async def suspend(self, user_id: int, rule_id: int) -> RecurringRule:
        rule = await self._get_editable(user_id, rule_id)
        if rule.status != "active":
            raise ConflictError(msg.ONLY_ACTIVE_CAN_SUSPEND)
        rule.status = "suspended"
        return await self.dao.save(rule)

    async def resume(self, user_id: int, rule_id: int) -> RecurringRule:
        rule = await self._get_editable(user_id, rule_id)
        if rule.status != "suspended":
            raise ConflictError(msg.ONLY_SUSPENDED_CAN_RESUME)
        self._skip_suspended_occurrences(rule)
        rule.status = "active"
        return await self.dao.save(rule)

    async def delete(self, user_id: int, rule_id: int) -> None:
        rule = await self.get(user_id, rule_id)
        if rule.is_installment or rule.id_goal is not None:
            raise ConflictError(msg.MANAGED_ELSEWHERE)
        await self.dao.delete(rule)

    # -- rules managed by other modules -------------------------------------------------------
    # Goal accruals (SS5, RF_OBI_1) and installment plans applied from the Alternative
    # Simulator (SS6, RF_CF_6) are recurring rules too, but the user cannot edit or delete
    # them from this module (msg.MANAGED_ELSEWHERE). Their owners change them only through these
    # methods, so no other module writes to `recurring_rule` directly (SDD 3.1).

    async def create_goal_accrual(
        self,
        user_id: int,
        *,
        id_goal: int,
        id_category: int,
        name: str,
        amount: Decimal,
        frequency: str,
        first_occurrence_date: date,
        end_date: date,
    ) -> RecurringRule:
        """Saving rule linked to a goal: every occurrence is an expense that reduces the STS."""
        rule = RecurringRule(
            id_user=user_id,
            id_goal=id_goal,
            id_category=id_category,
            name=name,
            type="saving",
            amount=amount,
            frequency=frequency,
            first_occurrence_date=first_occurrence_date,
            end_date=end_date,
            is_installment=False,
            status="active",
        )
        return await self.dao.add(rule)

    async def create_installment_plan(
        self,
        user_id: int,
        *,
        id_category: int,
        name: str,
        amount: Decimal,
        first_occurrence_date: date,
        end_date: date,
    ) -> RecurringRule:
        """Monthly expense with an end date: the installments of a purchase (RF_PRE_3)."""
        await self._check_category(user_id, id_category, "expense")
        self._check_first_date(first_occurrence_date)
        rule = RecurringRule(
            id_user=user_id,
            id_category=id_category,
            name=name,
            type="expense",
            amount=amount,
            frequency="monthly",
            first_occurrence_date=first_occurrence_date,
            end_date=end_date,
            is_installment=True,
            status="active",
        )
        return await self.dao.add(rule)

    async def get_goal_accrual(self, user_id: int, goal_id: int) -> RecurringRule | None:
        return await self.dao.get_by_goal(goal_id, user_id)

    async def update_goal_accrual(
        self, user_id: int, goal_id: int, **changes: object
    ) -> RecurringRule | None:
        """Apply the goal's changes (name, amount, frequency, end date, status) to its rule."""
        rule = await self.dao.get_by_goal(goal_id, user_id)
        if rule is None:
            return None
        if rule.status == "suspended" and changes.get("status") == "active":
            self._skip_suspended_occurrences(rule)
        for field, value in changes.items():
            setattr(rule, field, value)
        return await self.dao.save(rule)

    async def delete_goal_accrual(self, user_id: int, goal_id: int) -> None:
        rule = await self.dao.get_by_goal(goal_id, user_id)
        if rule is not None:
            await self.dao.delete(rule)

    # -- helpers -----------------------------------------------------------------------------

    def _skip_suspended_occurrences(self, rule: RecurringRule) -> None:
        """Mark as processed the occurrences that fell due while the rule was suspended.

        The Scheduler registers every occurrence after `last_processed_occurrence_date`, so
        without this a resumed rule would register at once all the occurrences of the
        suspension. Today's occurrence is not skipped: it is registered as usual.
        """
        skipped = occurrences_between(
            rule.first_occurrence_date,
            rule.frequency,
            rule.last_processed_occurrence_date,
            self._today() - timedelta(days=1),
            rule.end_date,
        )
        if skipped:
            rule.last_processed_occurrence_date = skipped[-1]

    async def _get_editable(self, user_id: int, rule_id: int) -> RecurringRule:
        rule = await self.get(user_id, rule_id)
        if rule.is_installment or rule.id_goal is not None:
            raise ConflictError(msg.MANAGED_ELSEWHERE)
        if rule.status == "terminated":
            raise ConflictError(msg.RULE_TERMINATED)
        return rule

    async def _check_category(self, user_id: int, category_id: int, rule_type: str) -> None:
        category_type = await self.dao.get_category_type(category_id, user_id)
        if category_type is None:
            raise NotFoundError(msg.CATEGORY_NOT_FOUND)
        if category_type not in _ALLOWED_CATEGORY_TYPES[rule_type]:
            raise AppException(msg.CATEGORY_INCOMPATIBLE)

    def _check_first_date(self, first: date) -> None:
        if first < self._today():
            raise AppException(msg.FIRST_DATE_IN_PAST)

    @staticmethod
    def _check_end_date(first: date, end: date | None) -> None:
        if end is not None and end <= first:
            raise AppException(msg.END_DATE_NOT_AFTER_FIRST)
