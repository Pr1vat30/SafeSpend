"""Daily checks of other modules started by the Scheduler (SDD 4.2, runDailyChecks).

- `run_goal_checks`: SS5 checkGoalStatus, completes or expires the goals (RF_OBI_2);
- `run_achievement_checks`: SS4 checkAchievements, unlocks the achievements (RF_PRE_6).

Each check runs in its own database transaction: a failure is logged, rolled back and retried
the next day, without stopping the other checks (RNF_AF_6).
"""

from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.config.database import AsyncSessionLocal
from app.config.logging import get_logger
from app.dao.achievement.achievement_dao import AchievementDAO
from app.dao.cashflow.cashflow_dao import CashFlowDAO
from app.dao.goal.goal_dao import GoalDAO
from app.dao.profile.profile_dao import FinancialProfileDAO
from app.dao.recurring_rule.recurring_rule_dao import RecurringRuleDAO
from app.dao.transaction.balance_snapshot_dao import BalanceSnapshotDAO
from app.dao.transaction.category_dao import CategoryDAO
from app.dao.transaction.transaction_dao import TransactionDAO
from app.service.achievement.achievement_service import AchievementService
from app.service.goal.goal_service import GoalService
from app.service.recurring_rule.recurring_rule_service import RecurringRuleService

logger = get_logger(__name__)


def goal_service(session: AsyncSession) -> GoalService:
    return GoalService(
        goal_dao=GoalDAO(session),
        rules=RecurringRuleService(RecurringRuleDAO(session)),
        category_dao=CategoryDAO(session),
        transaction_dao=TransactionDAO(session),
        cashflow_dao=CashFlowDAO(session),
    )


def achievement_service(session: AsyncSession) -> AchievementService:
    return AchievementService(
        achievement_dao=AchievementDAO(session),
        snapshot_dao=BalanceSnapshotDAO(session),
        profile_dao=FinancialProfileDAO(session),
        cashflow_dao=CashFlowDAO(session),
    )


async def run_goal_checks(today: date) -> int:
    """Returns the number of goals completed or expired, -1 if the check failed."""
    async with AsyncSessionLocal() as session:
        try:
            changed = await goal_service(session).check_goal_status(today)
            await session.commit()
        except Exception:
            await session.rollback()
            logger.exception("Scheduler: verifica degli obiettivi fallita, riprovo domani")
            return -1
    logger.info("Obiettivi %s: %s aggiornati", today, changed)
    return changed


async def run_achievement_checks(today: date) -> int:
    """Returns the number of achievements unlocked, -1 if the check failed."""
    async with AsyncSessionLocal() as session:
        try:
            unlocked = await achievement_service(session).check_achievements(today)
            await session.commit()
        except Exception:
            await session.rollback()
            logger.exception("Scheduler: verifica degli achievement fallita, riprovo domani")
            return -1
    logger.info("Achievement %s: %s sbloccati", today, unlocked)
    return unlocked
