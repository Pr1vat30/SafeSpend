"""Routes of SS4, achievements (RF_PRE_6): /achievements. Controllers hold no business logic."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.controller.profile.dependencies import CurrentUser
from app.api.dto.achievement.schema import AchievementList
from app.api.dto.common.response import APIResponse
from app.core.dependencies import DbSession
from app.dao.achievement.achievement_dao import AchievementDAO
from app.dao.cashflow.cashflow_dao import CashFlowDAO
from app.dao.profile.profile_dao import FinancialProfileDAO
from app.dao.transaction.balance_snapshot_dao import BalanceSnapshotDAO
from app.service.achievement import messages as msg
from app.service.achievement.achievement_service import AchievementService

router = APIRouter(prefix=msg.ACHIEVEMENT_PREFIX, tags=[msg.ACHIEVEMENT_TAG])


def get_achievement_service(db: DbSession) -> AchievementService:
    return AchievementService(
        achievement_dao=AchievementDAO(db),
        snapshot_dao=BalanceSnapshotDAO(db),
        profile_dao=FinancialProfileDAO(db),
        cashflow_dao=CashFlowDAO(db),
    )


Service = Annotated[AchievementService, Depends(get_achievement_service)]


@router.get("", response_model=APIResponse[AchievementList])
async def list_achievements(user: CurrentUser, service: Service):
    """Achievement del catalogo («Buffer intatto», «Saldo allineato») con stato di sblocco e
    avanzamento, e numero di traguardi sbloccati sul totale (RF_PRE_6)."""
    items = await service.get_achievements(user.id_user)
    return APIResponse.ok(
        AchievementList(
            achievements=items,
            unlocked_count=sum(1 for item in items if item.unlocked),
            total_count=len(items),
        )
    )
