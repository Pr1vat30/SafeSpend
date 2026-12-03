"""Routes of the planned transactions (RF_CF_6). Controllers hold no business logic."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status

from app.api.controller.profile.dependencies import CurrentUser
from app.api.dto.common.response import APIResponse
from app.api.dto.planned_transaction.schema import (
    PlannedStatus,
    PlannedTransactionConfirm,
    PlannedTransactionCreate,
    PlannedTransactionPostpone,
    PlannedTransactionRead,
    PlannedTransactionUpdate,
    PlannedType,
)
from app.core.dependencies import DbSession
from app.dao.planned_transaction.planned_transaction_dao import PlannedTransactionDAO
from app.service.alert.alert_job import refresh_user_alerts
from app.service.planned_transaction import messages as msg
from app.service.planned_transaction.planned_transaction_service import PlannedTransactionService

router = APIRouter(prefix=msg.PLANNED_PREFIX, tags=[msg.PLANNED_TAG])


def get_planned_transaction_service(db: DbSession) -> PlannedTransactionService:
    return PlannedTransactionService(PlannedTransactionDAO(db))


Service = Annotated[PlannedTransactionService, Depends(get_planned_transaction_service)]


@router.post(
    "", response_model=APIResponse[PlannedTransactionRead], status_code=status.HTTP_201_CREATED
)
async def create_planned(
    body: PlannedTransactionCreate, user: CurrentUser, service: Service, background: BackgroundTasks
):
    """Registra un'entrata o un'uscita futura non ricorrente (RF_CF_6): tipo, importo maggiore di
    zero, data futura entro 24 mesi, categoria compatibile e descrizione facoltativa.

    400 data passata, oltre 24 mesi o categoria incompatibile con il tipo; 404 categoria
    inesistente; 422 dati malformati.
    """
    planned = await service.create(user.id_user, body)
    background.add_task(refresh_user_alerts, user.id_user)  # RF_CG_3
    return APIResponse.ok(planned)


@router.get("", response_model=APIResponse[list[PlannedTransactionRead]])
async def list_planned(
    user: CurrentUser,
    service: Service,
    planned_status: Annotated[PlannedStatus | None, Query(alias="status")] = None,
    planned_type: Annotated[PlannedType | None, Query(alias="type")] = None,
    date_from: Annotated[date | None, Query(alias="dateFrom")] = None,
    date_to: Annotated[date | None, Query(alias="dateTo")] = None,
):
    """Movimenti pianificati dell'utente (RF_CF_6), filtrabili per stato, tipo e periodo (date in
    formato ISO, es. 2026-12-31)."""
    planned_list = await service.list_transactions(
        user.id_user, planned_status, planned_type, date_from, date_to
    )
    return APIResponse.ok(planned_list)


@router.get("/pending-incomes", response_model=APIResponse[list[PlannedTransactionRead]])
async def list_pending_incomes(user: CurrentUser, service: Service):
    """Entrate pianificate giunte alla data e in attesa di conferma dell'incasso (RF_CF_6)."""
    planned_list = await service.list_pending_incomes(user.id_user)
    return APIResponse.ok(planned_list)


@router.get("/{planned_id}", response_model=APIResponse[PlannedTransactionRead])
async def get_planned(planned_id: int, user: CurrentUser, service: Service):
    """Dettaglio di un movimento pianificato dell'utente (RF_CF_6).

    404 se non esiste o è di un altro utente.
    """
    planned = await service.get(user.id_user, planned_id)
    return APIResponse.ok(planned)


@router.patch("/{planned_id}", response_model=APIResponse[PlannedTransactionRead])
async def update_planned(
    planned_id: int,
    body: PlannedTransactionUpdate,
    user: CurrentUser,
    service: Service,
    background: BackgroundTasks,
):
    """Modifica un movimento ancora pianificato (RF_CF_6), con le stesse regole della creazione.

    404 movimento inesistente o di un altro utente; 409 se è già registrato, annullato o in
    attesa di conferma.
    """
    planned = await service.update(user.id_user, planned_id, body)
    background.add_task(refresh_user_alerts, user.id_user)  # RF_CG_3
    return APIResponse.ok(planned)


@router.post("/{planned_id}/confirm", response_model=APIResponse[PlannedTransactionRead])
async def confirm_or_reject_income(
    planned_id: int,
    body: PlannedTransactionConfirm,
    user: CurrentUser,
    service: Service,
    background: BackgroundTasks,
):
    """Conferma (confirm=true) o rifiuta (confirm=false) un'entrata in attesa: la conferma crea la
    transazione reale (RF_CF_6). 409 se l'entrata non è in attesa di conferma."""
    planned = await service.confirm_or_reject_income(user.id_user, planned_id, body.confirm)
    background.add_task(refresh_user_alerts, user.id_user)  # RF_CG_3
    return APIResponse.ok(planned)


@router.post("/{planned_id}/postpone", response_model=APIResponse[PlannedTransactionRead])
async def postpone_income(
    planned_id: int,
    body: PlannedTransactionPostpone,
    user: CurrentUser,
    service: Service,
    background: BackgroundTasks,
):
    """Sposta a una nuova data un'entrata in attesa di conferma, che torna nella proiezione
    (RF_CF_6)."""
    planned = await service.postpone_income(user.id_user, planned_id, body.new_date)
    background.add_task(refresh_user_alerts, user.id_user)  # RF_CG_3
    return APIResponse.ok(planned)


@router.post("/{planned_id}/cancel", response_model=APIResponse[PlannedTransactionRead])
async def cancel_planned(
    planned_id: int, user: CurrentUser, service: Service, background: BackgroundTasks
):
    """Annulla un movimento ancora pianificato, prima della sua data; resta nello storico
    (RF_CF_6)."""
    planned = await service.cancel(user.id_user, planned_id)
    background.add_task(refresh_user_alerts, user.id_user)  # RF_CG_3
    return APIResponse.ok(planned)


@router.delete("/{planned_id}", response_model=APIResponse[None])
async def delete_planned(
    planned_id: int, user: CurrentUser, service: Service, background: BackgroundTasks
):
    """Elimina un movimento pianificato dell'utente (RF_CF_6).

    404 movimento inesistente o di un altro utente; 409 se è già stato registrato come
    transazione.
    """
    await service.delete(user.id_user, planned_id)
    background.add_task(refresh_user_alerts, user.id_user)  # RF_CG_3
    return APIResponse.ok(None)
