"""Import every model here so metadata is complete (e.g. for future migrations)."""

from app.models.alert.alert_model import AlertModel  # noqa: F401
from app.models.common.base import Base
from app.models.planned_transaction import planned_transaction_model  # noqa: F401
from app.models.profile.profile_model import FinancialProfile, User  # noqa: F401
from app.models.recurring_rule.recurring_rule_model import RecurringRuleModel  # noqa: F401

__all__ = ["Base", "RecurringRuleModel"]
