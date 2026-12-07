"""Import every model here so metadata is complete (e.g. for future migrations).

The table `daily_sts` has no ORM model: DailyStsDAO accesses it with plain SQL.
"""

from app.models.achievements import Achievement, UserAchievement
from app.models.alert.alert_model import Alert
from app.models.common.base import Base
from app.models.goal import Goal
from app.models.planned_transaction.planned_transaction_model import PlannedTransaction
from app.models.profile.profile_model import FinancialProfile, User
from app.models.recurring_rule.recurring_rule_model import RecurringRule
from app.models.transaction.balance_snapshot_model import BalanceSnapshot
from app.models.transaction.category_model import Category
from app.models.transaction.transaction_model import Transaction

__all__ = [
    "Achievement",
    "Alert",
    "BalanceSnapshot",
    "Base",
    "Category",
    "FinancialProfile",
    "Goal",
    "PlannedTransaction",
    "RecurringRule",
    "Transaction",
    "User",
    "UserAchievement",
]
