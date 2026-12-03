"""Data access for recurring rules. Queries only: `flush()`, never `commit()`."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dao.transaction.category_dao import CategoryDAO
from app.models.recurring_rule.recurring_rule_model import RecurringRule


class RecurringRuleDAO:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def add(self, rule: RecurringRule) -> RecurringRule:
        self.db.add(rule)
        return await self.save(rule)

    async def save(self, rule: RecurringRule) -> RecurringRule:
        """Write pending changes and reload the row (picks up server-side defaults)."""
        await self.db.flush()
        await self.db.refresh(rule)
        return rule

    async def get_by_id_for_user(self, rule_id: int, user_id: int) -> RecurringRule | None:
        """Return the rule only if it belongs to the user (isolation between users, RNF_SE_3)."""
        stmt = select(RecurringRule).where(
            RecurringRule.id_recurring_rule == rule_id,
            RecurringRule.id_user == user_id,
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def list_by_user(self, user_id: int, status: str | None = None):
        stmt = select(RecurringRule).where(RecurringRule.id_user == user_id)
        if status is not None:
            stmt = stmt.where(RecurringRule.status == status)
        stmt = stmt.order_by(RecurringRule.first_occurrence_date, RecurringRule.id_recurring_rule)
        return list((await self.db.execute(stmt)).scalars().all())

    async def get_by_goal(self, goal_id: int, user_id: int) -> RecurringRule | None:
        """The accrual rule linked to a goal (at most one, uq_rule_goal)."""
        stmt = select(RecurringRule).where(
            RecurringRule.id_goal == goal_id,
            RecurringRule.id_user == user_id,
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def delete(self, rule: RecurringRule) -> None:
        await self.db.delete(rule)
        await self.db.flush()

    async def get_category_type(self, category_id: int, user_id: int) -> str | None:
        """Type ('income', 'expense', 'both') of a category the user may use, else None."""
        category = await CategoryDAO(self.db).get_visible(user_id, category_id)
        return category.type if category is not None else None
