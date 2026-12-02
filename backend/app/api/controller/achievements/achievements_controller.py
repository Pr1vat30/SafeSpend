from fastapi import APIRouter, Depends, status

from app.api.controller.profile.dependencies import CurrentUser
from app.api.dto.achievements.achievements_dto import AchievementListResponseDTO
from app.core.dependencies import DbSession
from app.dao.achievements.achievement_dao import AchievementDAO
from app.dao.cashflow.cashflow_dao import CashFlowDAO
from app.dao.profile.profile_dao import FinancialProfileDAO
from app.dao.transaction.balance_snapshot_dao import BalanceSnapshotDAO
from app.service.achievements.achievements_service import AchievementService


def get_achievement_service(db: DbSession) -> AchievementService:
    return AchievementService(
        achievement_dao=AchievementDAO(db),
        snapshot_dao=BalanceSnapshotDAO(db),
        profile_dao=FinancialProfileDAO(db),
        cashflow_dao=CashFlowDAO(db),
    )


router = APIRouter(
    prefix="/achievements",
    tags=["Achievements"],
)


@router.get(
    "",
    response_model=AchievementListResponseDTO,
    status_code=status.HTTP_200_OK,
    summary="Recupera gli achievement e i progressi dell'utente",
)
async def get_user_achievements(
    user: CurrentUser,
    achievement_service: AchievementService = Depends(get_achievement_service),
) -> AchievementListResponseDTO:
    """Achievement dell'utente con stato di sblocco e avanzamento (RF_PRE_6): «Buffer intatto» e
    «Saldo allineato», verificati con regole fisse; restituisce anche il numero di traguardi
    sbloccati sul totale.
    """
    items = await achievement_service.get_user_achievements(user.id_user)
    unlocked_count = sum(1 for item in items if item.unlocked)

    return AchievementListResponseDTO(
        achievements=items,
        unlocked_count=unlocked_count,
        total_count=len(items),
    )
