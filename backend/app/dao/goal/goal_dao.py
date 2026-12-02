"""DAO for `goal` (RF_OBI_1–4). Uses `flush()`, never `commit()`."""

from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.goal.goal_model import Goal
from app.models.recurring_rule.recurring_rule_model import RecurringRuleModel
from app.models.transaction.transaction_model import Transaction


class GoalDAO:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_all_by_user(self, user_id: int) -> list[Goal]:
        result = await self.db.execute(
            select(Goal)
            .where(Goal.id_user == user_id)
            .order_by(Goal.deadline.asc(), Goal.id_goal.asc())
        )
        return list(result.scalars().all())

    async def get_by_id(self, goal_id: int, user_id: int) -> Goal | None:
        result = await self.db.execute(
            select(Goal).where(Goal.id_goal == goal_id, Goal.id_user == user_id)
        )
        return result.scalar_one_or_none()

    async def get_saved_amount(self, goal_id: int, user_id: int) -> Decimal:
        """Computes saved amount from transactions linked to this goal's recurring rule."""
        stmt = (
            select(func.coalesce(func.sum(Transaction.amount), 0))
            .join(
                RecurringRuleModel,
                Transaction.id_recurring_rule == RecurringRuleModel.id_recurring_rule,
            )
            .where(
                RecurringRuleModel.id_goal == goal_id,
                Transaction.id_user == user_id,
            )
        )
        val = await self.db.scalar(stmt)
        return Decimal(str(val or 0)).quantize(Decimal("0.01"))

    async def get_linked_rule_id(self, goal_id: int, user_id: int) -> int | None:
        stmt = (
            select(RecurringRuleModel.id_recurring_rule)
            .where(
                RecurringRuleModel.id_goal == goal_id,
                RecurringRuleModel.id_user == user_id,
            )
            .limit(1)
        )
        return await self.db.scalar(stmt)

    async def create(self, goal: Goal) -> Goal:
        self.db.add(goal)
        await self.db.flush()
        await self.db.refresh(goal)
        return goal

    async def update(self, goal: Goal) -> Goal:
        await self.db.flush()
        await self.db.refresh(goal)
        return goal

    async def delete(self, goal: Goal) -> None:
        await self.db.delete(goal)
        await self.db.flush()
