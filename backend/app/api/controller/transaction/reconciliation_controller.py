"""Reconciliation routes: HTTP layer only, business rules live in `ReconciliationService`."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status

from app.api.controller.transaction.dependencies import CurrentUserId
from app.api.dto.common.response import APIResponse
from app.api.dto.transaction.reconciliation_schema import (
    ReconciliationCreate,
    ReconciliationHistory,
    ReconciliationPreview,
    ReconciliationRead,
)
from app.core.dependencies import DbSession
from app.dao.transaction.balance_snapshot_dao import BalanceSnapshotDAO
from app.dao.transaction.transaction_dao import TransactionDAO
from app.service.alert.alert_job import refresh_user_alerts
from app.service.transaction import messages
from app.service.transaction.reconciliation_service import ReconciliationService

router = APIRouter(prefix=messages.RECONCILIATION_PREFIX, tags=[messages.RECONCILIATION_TAG])


def get_reconciliation_service(db: DbSession) -> ReconciliationService:
    return ReconciliationService(BalanceSnapshotDAO(db), TransactionDAO(db))


Service = Annotated[ReconciliationService, Depends(get_reconciliation_service)]


@router.get("/preview", response_model=APIResponse[ReconciliationPreview])
async def preview_reconciliation(
    service: Service,
    user_id: CurrentUserId,
    reconciliation_date: Annotated[date | None, Query()] = None,
):
    """Saldo calcolato fino a `reconciliation_date` e ultima riconciliazione, con il promemoria
    dopo 7 giorni (RF_SAL_1, RF_SAL_2)."""
    target_date, calculated, latest, days_since, reminder = await service.preview(
        user_id, reconciliation_date
    )
    body = ReconciliationPreview(
        reconciliation_date=target_date,
        calculated_balance=calculated,
        last_reconciliation=ReconciliationRead.model_validate(latest) if latest else None,
        days_since_last_reconciliation=days_since,
        reconciliation_reminder=reminder,
    )
    return APIResponse.ok(body)


@router.get("", response_model=APIResponse[ReconciliationHistory])
async def list_reconciliations(service: Service, user_id: CurrentUserId):
    """Storico delle riconciliazioni (dalla più recente) e saldo calcolato attuale (RF_SAL_1)."""
    items, current_balance = await service.list_reconciliations(user_id)
    body = ReconciliationHistory(
        items=[ReconciliationRead.model_validate(item) for item in items],
        count=len(items),
        current_calculated_balance=current_balance,
    )
    return APIResponse.ok(body)


@router.post(
    "", response_model=APIResponse[ReconciliationRead], status_code=status.HTTP_201_CREATED
)
async def create_reconciliation(
    payload: ReconciliationCreate,
    service: Service,
    user_id: CurrentUserId,
    background: BackgroundTasks,
):
    """Registra il saldo reale e, se diverso dal saldo calcolato, la transazione di Rettifica
    (RF_SAL_1)."""
    snapshot, adjusted = await service.reconcile(
        user_id, payload.real_balance, payload.reconciliation_date, payload.description
    )
    background.add_task(refresh_user_alerts, user_id)  # RF_CG_3
    message = messages.RECONCILIATION_CREATED if adjusted else messages.RECONCILIATION_NO_ADJUSTMENT
    return APIResponse.ok(ReconciliationRead.model_validate(snapshot), message)


@router.get("/{snapshot_id}", response_model=APIResponse[ReconciliationRead])
async def get_reconciliation(snapshot_id: int, service: Service, user_id: CurrentUserId):
    """Dettaglio di una riconciliazione dell'utente: saldo reale, saldo calcolato, data ed eventuale
    transazione di rettifica (RF_SAL_1).

    404 se non esiste o è di un altro utente.
    """
    snapshot = await service.get_reconciliation(user_id, snapshot_id)
    return APIResponse.ok(ReconciliationRead.model_validate(snapshot))
