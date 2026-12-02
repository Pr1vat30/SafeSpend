from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from app.api.dto.achievements.achievements_dto import AchievementStatusDTO
from app.dao.achievements.achievement_dao import AchievementDAO
from app.dao.cashflow.cashflow_dao import CashFlowDAO
from app.dao.profile.profile_dao import FinancialProfileDAO
from app.dao.transaction.balance_snapshot_dao import BalanceSnapshotDAO

ROME_TZ = ZoneInfo("Europe/Rome")


class AchievementService:
    """
    SS4 - Gestione Achievements (RF_PRE_6).
    Gestisce:
    1. Consultazione catalogo + avanzamento per la UI.
    2. Verifica deterministica giornaliera delle regole fisse per lo Scheduler:
       - 'Buffer intatto': saldo reale mai sotto il Safety Buffer negli ultimi 30 giorni.
       - 'Saldo allineato': almeno una riconciliazione a settimana per 4 settimane consecutive.
    """

    def __init__(
        self,
        achievement_dao: AchievementDAO,
        snapshot_dao: BalanceSnapshotDAO,
        profile_dao: FinancialProfileDAO,
        cashflow_dao: CashFlowDAO,
    ):
        self.achievement_dao = achievement_dao
        self.snapshot_dao = snapshot_dao
        self.profile_dao = profile_dao
        self.cashflow_dao = cashflow_dao

    async def get_user_achievements(self, user_id: int) -> list[AchievementStatusDTO]:
        """Restituisce tutti gli achievement del catalogo con stato e avanzamento."""
        today = datetime.now(ROME_TZ).date()
        catalog = await self.achievement_dao.list_all()
        unlocked_map = await self.achievement_dao.list_unlocked_by_user(user_id)

        results: list[AchievementStatusDTO] = []

        for ach in catalog:
            rule_type = ach.criterion.get("type")
            target = int(ach.criterion.get("target", 30 if rule_type == "buffer_intact_30d" else 4))
            user_entry = unlocked_map.get(ach.id_achievement)
            is_unlocked = user_entry is not None
            unlocked_at = user_entry.unlocked_at if user_entry is not None else None

            if is_unlocked:
                current = target
            else:
                current = await self._compute_current_progress(user_id, rule_type, target, today)

            results.append(
                AchievementStatusDTO(
                    id_achievement=ach.id_achievement,
                    name=ach.name,
                    description=ach.description,
                    badge_path=ach.badge_path,
                    unlocked=is_unlocked,
                    unlocked_at=unlocked_at,
                    progress_current=min(current, target),
                    progress_target=target,
                )
            )

        return results

    async def check_and_unlock_for_user(
        self, user_id: int, reference_date: date | None = None
    ) -> list[int]:
        """Invocato dallo Scheduler giornaliero (RF_PRE_6, RNF_AF_6)."""
        today = reference_date or datetime.now(ROME_TZ).date()
        catalog = await self.achievement_dao.list_all()
        unlocked_map = await self.achievement_dao.list_unlocked_by_user(user_id)

        newly_unlocked: list[int] = []

        for ach in catalog:
            if ach.id_achievement in unlocked_map:
                continue

            rule_type = ach.criterion.get("type")
            target = int(ach.criterion.get("target", 30 if rule_type == "buffer_intact_30d" else 4))
            current = await self._compute_current_progress(user_id, rule_type, target, today)

            if current >= target:
                await self.achievement_dao.unlock(
                    id_user=user_id,
                    id_achievement=ach.id_achievement,
                )
                newly_unlocked.append(ach.id_achievement)

        return newly_unlocked

    async def _compute_current_progress(
        self, user_id: int, rule_type: str | None, target: int, today: date
    ) -> int:
        if rule_type == "buffer_intact_30d":
            return await self._count_consecutive_days_above_buffer(user_id, today, max_days=target)
        if rule_type == "reconciled_4_weeks":
            return await self._count_consecutive_reconciled_weeks(user_id, today, max_weeks=target)
        return 0

    async def _count_consecutive_days_above_buffer(
        self, user_id: int, today: date, max_days: int = 30
    ) -> int:
        """Conta i giorni consecutivi (a ritroso da oggi) con saldo >= safety_buffer."""
        profile = await self.profile_dao.get(user_id)
        if not profile or profile.safety_buffer <= Decimal("0.00"):
            return 0

        streak = 0
        for offset in range(max_days):
            day = today - timedelta(days=offset)
            bal = await self.cashflow_dao.get_starting_balance(user_id, day)
            if bal is None or bal < profile.safety_buffer:
                break
            streak += 1

        return streak

    async def _count_consecutive_reconciled_weeks(
        self, user_id: int, today: date, max_weeks: int = 4
    ) -> int:
        """Conta quante settimane consecutive (da oggi) hanno almeno una riconciliazione."""
        snapshots = await self.snapshot_dao.list_by_user(user_id)
        reconciliation_dates = {s.reconciliation_date for s in snapshots}

        consecutive_weeks = 0
        for w in range(max_weeks):
            window_end = today - timedelta(days=w * 7)
            window_start = window_end - timedelta(days=6)
            has_recon = any(window_start <= d <= window_end for d in reconciliation_dates)
            if not has_recon:
                break
            consecutive_weeks += 1

        return consecutive_weeks
