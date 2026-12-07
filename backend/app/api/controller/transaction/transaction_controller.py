"""Transaction routes (RF_TRA_1-4): HTTP layer only, business rules live in `TransactionService`."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status

from app.api.controller.transaction.dependencies import CurrentUserId
from app.api.dto.common.response import APIResponse
from app.api.dto.transaction.schema import (
    TransactionCreate,
    TransactionList,
    TransactionRead,
    TransactionTotals,
    TransactionType,
    TransactionUpdate,
)
from app.core.dependencies import DbSession
from app.dao.transaction.balance_snapshot_dao import BalanceSnapshotDAO
from app.dao.transaction.category_dao import CategoryDAO
from app.dao.transaction.transaction_dao import TransactionDAO
from app.service.alert.alert_job import refresh_user_alerts
from app.service.transaction import messages as msg
from app.service.transaction.transaction_service import TransactionService

router = APIRouter(prefix=msg.TRANSACTION_PREFIX, tags=[msg.TRANSACTION_TAG])


def get_transaction_service(db: DbSession) -> TransactionService:
    return TransactionService(TransactionDAO(db), CategoryDAO(db), BalanceSnapshotDAO(db))


Service = Annotated[TransactionService, Depends(get_transaction_service)]


@router.get("", response_model=APIResponse[TransactionList])
async def list_transactions(
    service: Service,
    user_id: CurrentUserId,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
    transaction_type: Annotated[TransactionType | None, Query(alias="type")] = None,
    id_category: Annotated[int | None, Query(gt=0)] = None,
):
    """Transazioni dell'utente dalla più recente, con i totali di entrate e uscite; filtri
    per periodo, tipo e categoria (RF_TRA_2)."""
    items, totals = await service.list_transactions(
        user_id, date_from, date_to, transaction_type, id_category
    )
    body = TransactionList(
        items=[TransactionRead.model_validate(item) for item in items],
        totals=TransactionTotals(**totals),
        count=len(items),
    )
    return APIResponse.ok(body)


@router.post("", response_model=APIResponse[TransactionRead], status_code=status.HTTP_201_CREATED)
async def create_transaction(
    payload: TransactionCreate,
    service: Service,
    user_id: CurrentUserId,
    background: BackgroundTasks,
):
    """Registra una transazione (RF_TRA_1): tipo entrata o uscita, importo maggiore di zero con al
    massimo due decimali, data non successiva a oggi, categoria compatibile e descrizione
    facoltativa. STS e proiezione vengono ricalcolati.

    400 categoria incompatibile con il tipo; 404 categoria inesistente; 422 dati non validi.
    """
    transaction, message = await service.create_transaction(
        user_id,
        payload.type,
        payload.amount,
        payload.transaction_date,
        payload.id_category,
        payload.description,
        payload.origin,
    )
    background.add_task(refresh_user_alerts, user_id)  # RF_CG_3
    return APIResponse.ok(TransactionRead.model_validate(transaction), message)


@router.get("/{transaction_id}", response_model=APIResponse[TransactionRead])
async def get_transaction(transaction_id: int, service: Service, user_id: CurrentUserId):
    """Dettaglio di una transazione dell'utente (RF_TRA_2).

    404 se non esiste o è di un altro utente.
    """
    transaction = await service.get_transaction(user_id, transaction_id)
    return APIResponse.ok(TransactionRead.model_validate(transaction))


@router.put("/{transaction_id}", response_model=APIResponse[TransactionRead])
async def update_transaction(
    transaction_id: int,
    payload: TransactionUpdate,
    service: Service,
    user_id: CurrentUserId,
    background: BackgroundTasks,
):
    """Modifica una transazione con le stesse regole della registrazione (RF_TRA_3). Le rettifiche
    di riconciliazione non sono modificabili; se la data è anteriore all'ultima riconciliazione
    il saldo di partenza non cambia e viene proposta una nuova riconciliazione (RF_SAL_1).

    400 transazione non modificabile o categoria incompatibile; 404 transazione o categoria
    inesistente; 422 dati non validi.
    """
    transaction, message = await service.update_transaction(
        user_id,
        transaction_id,
        payload.type,
        payload.amount,
        payload.transaction_date,
        payload.id_category,
        payload.description,
    )
    background.add_task(refresh_user_alerts, user_id)  # RF_CG_3
    return APIResponse.ok(TransactionRead.model_validate(transaction), message)


@router.delete("/{transaction_id}", response_model=APIResponse[None])
async def delete_transaction(
    transaction_id: int, service: Service, user_id: CurrentUserId, background: BackgroundTasks
):
    """Cancella una transazione dell'utente (RF_TRA_4); STS e proiezione vengono ricalcolati. Le
    rettifiche di riconciliazione non sono cancellabili.

    400 transazione non cancellabile; 404 transazione inesistente o di un altro utente.
    """
    message = await service.delete_transaction(user_id, transaction_id)
    background.add_task(refresh_user_alerts, user_id)  # RF_CG_3
    return APIResponse.ok(None, message)
