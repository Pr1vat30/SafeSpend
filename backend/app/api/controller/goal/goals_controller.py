from fastapi import APIRouter, Depends, status

from app.api.controller.profile.dependencies import CurrentUser
from app.api.dto.goal.goals_dto import (
    GoalContributionDTO,
    GoalCreateDTO,
    GoalExtendDeadlineDTO,
    GoalListResponseDTO,
    GoalResponseDTO,
    GoalUpdateDTO,
)
from app.core.dependencies import DbSession
from app.dao.cashflow.cashflow_dao import CashFlowDAO
from app.dao.goal.goal_dao import GoalDAO
from app.dao.recurring_rule.recurring_rule_dao import RecurringRuleDAO
from app.dao.transaction.category_dao import CategoryDAO
from app.dao.transaction.transaction_dao import TransactionDAO
from app.service.goal.goals_service import GoalService


def get_goal_service(db: DbSession) -> GoalService:
    return GoalService(
        goal_dao=GoalDAO(db),
        recurring_rule_dao=RecurringRuleDAO(db),
        category_dao=CategoryDAO(db),
        transaction_dao=TransactionDAO(db),
        cashflow_dao=CashFlowDAO(db),
    )


router = APIRouter(
    prefix="/goals",
    tags=["Goals"],
)


@router.get(
    "",
    response_model=GoalListResponseDTO,
    status_code=status.HTTP_200_OK,
    summary="Elenca gli obiettivi di risparmio dell'utente (RF_OBI_3)",
)
async def get_user_goals(
    user: CurrentUser,
    goal_service: GoalService = Depends(get_goal_service),
) -> GoalListResponseDTO:
    """Obiettivi di risparmio dell'utente con importo accantonato, percentuale di completamento e
    data stimata di raggiungimento (RF_OBI_2).
    """
    return await goal_service.list_goals(user.id_user)


@router.post(
    "",
    response_model=GoalResponseDTO,
    status_code=status.HTTP_201_CREATED,
    summary="Crea un nuovo obiettivo di risparmio (RF_OBI_1, RF_OBI_2)",
)
async def create_goal(
    payload: GoalCreateDTO,
    user: CurrentUser,
    goal_service: GoalService = Depends(get_goal_service),
) -> GoalResponseDTO:
    """Crea un obiettivo di risparmio e la voce ricorrente di accantonamento collegata (RF_OBI_1).
    Prima del salvataggio simula l'accantonamento sulla proiezione: se porta il saldo sotto il
    Safety Buffer, la risposta contiene l'avviso nel campo `buffer_warning`.

    422 dati non validi (importo, scadenza, frequenza).
    """
    return await goal_service.create_goal(user.id_user, payload)


@router.patch(
    "/{goal_id}",
    response_model=GoalResponseDTO,
    status_code=status.HTTP_200_OK,
    summary="Modifica un obiettivo di risparmio esistente (RF_OBI_1)",
)
async def update_goal(
    goal_id: int,
    payload: GoalUpdateDTO,
    user: CurrentUser,
    goal_service: GoalService = Depends(get_goal_service),
) -> GoalResponseDTO:
    """Modifica nome, importo, scadenza o accantonamento di un obiettivo dell'utente (RF_OBI_1).

    400 accantonamento superiore all'importo da raggiungere; 404 obiettivo inesistente o di un
    altro utente; 422 dati non validi.
    """
    return await goal_service.update_goal(user.id_user, goal_id, payload)


@router.post(
    "/{goal_id}/contribute",
    response_model=GoalResponseDTO,
    status_code=status.HTTP_200_OK,
    summary="Registra un versamento/accantonamento sull'obiettivo (RF_OBI_3)",
)
async def contribute_to_goal(
    goal_id: int,
    payload: GoalContributionDTO,
    user: CurrentUser,
    goal_service: GoalService = Depends(get_goal_service),
) -> GoalResponseDTO:
    """Registra un versamento manuale sull'obiettivo e ne aggiorna l'avanzamento; al raggiungimento
    dell'importo l'obiettivo risulta completato (RF_OBI_2).

    404 obiettivo inesistente o di un altro utente; 422 importo non valido.
    """
    return await goal_service.add_contribution(user.id_user, goal_id, payload)


@router.post(
    "/{goal_id}/extend",
    response_model=GoalResponseDTO,
    status_code=status.HTTP_200_OK,
    summary="Proroga la scadenza di un obiettivo (RF_OBI_4)",
)
async def extend_goal_deadline(
    goal_id: int,
    payload: GoalExtendDeadlineDTO,
    user: CurrentUser,
    goal_service: GoalService = Depends(get_goal_service),
) -> GoalResponseDTO:
    """Proroga la scadenza di un obiettivo scaduto o non ancora raggiunto (RF_OBI_2).

    404 obiettivo inesistente o di un altro utente; 409 se la nuova scadenza non è successiva a
    quella attuale.
    """
    return await goal_service.extend_deadline(user.id_user, goal_id, payload)


@router.delete(
    "/{goal_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Elimina un obiettivo di risparmio (RF_OBI_1)",
)
async def delete_goal(
    goal_id: int,
    user: CurrentUser,
    goal_service: GoalService = Depends(get_goal_service),
) -> None:
    """Elimina un obiettivo dell'utente e interrompe gli accantonamenti collegati (RF_OBI_1).
    Risposta 204 senza contenuto.

    404 obiettivo inesistente o di un altro utente.
    """
    await goal_service.delete_goal(user.id_user, goal_id)
