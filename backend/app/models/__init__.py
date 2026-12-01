"""Import every model here so metadata is complete (e.g. for future migrations)."""

from app.models.alert.alert_model import AlertModel  # noqa: F401
from app.models.achievements import Achievement, UserAchievement  # noqa: F401
from app.models.common.base import Base
from app.models.planned_transaction import planned_transaction_model  # noqa: F401
from app.models.profile.profile_model import FinancialProfile, User
from app.models.recurring_rule.recurring_rule_model import RecurringRuleModel
from app.models.transaction.balance_snapshot_model import BalanceSnapshot
from app.models.transaction.category_model import Category
from app.models.transaction.transaction_model import Transaction
from app.models.goals import Goal  # noqa: F401
from app.models.profile.profile_model import FinancialProfile, User  # noqa: F401

__all__ = [
    "BalanceSnapshot",
    "Base",
    "Category",
    "FinancialProfile",
    "RecurringRuleModel",
    "Transaction",
    "User",
]
