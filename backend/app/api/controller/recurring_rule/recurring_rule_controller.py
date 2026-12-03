"""Routes of the recurring rules (RF_CF_2). Controllers hold no business logic."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status

from app.api.controller.profile.dependencies import CurrentUser
from app.api.dto.common.response import APIResponse
from app.api.dto.recurring_rule.schema import (
    AmountChangePreview,
    RecurringRuleCreate,
    RecurringRuleRead,
    RecurringRuleUpdate,
    RulePreviewRead,
    RuleStatus,
)
from app.core.dependencies import DbSession
from app.core.openapi import error_responses
from app.dao.cashflow.cashflow_dao import CashFlowDAO
from app.dao.recurring_rule.recurring_rule_dao import RecurringRuleDAO
from app.dao.simulation.simulation_dao import SimulationDAO
from app.service.alert.alert_job import refresh_user_alerts
from app.service.recurring_rule import messages as msg
from app.service.recurring_rule.recurring_rule_service import RecurringRuleService
from app.service.simulation.whatif_simulator import WhatIfSimulator

router = APIRouter(prefix=msg.RULE_PREFIX, tags=[msg.RULE_TAG])


def get_recurring_rule_service(db: DbSession) -> RecurringRuleService:
    simulator = WhatIfSimulator(CashFlowDAO(db), SimulationDAO(db))
    return RecurringRuleService(RecurringRuleDAO(db), simulator=simulator)


Service = Annotated[RecurringRuleService, Depends(get_recurring_rule_service)]


@router.post(
    "/preview",
    response_model=APIResponse[RulePreviewRead],
    responses=error_responses({409: "Saldo iniziale non ancora inserito"}),
)
async def preview_new_rule(body: RecurringRuleCreate, user: CurrentUser, service: Service):
    """Anteprima di una nuova voce ricorrente prima del salvataggio (RF_CF_2): STS e livello di
    rischio prima e dopo, simulati in memoria. Con esito Attenzione o Critico
    `needs_confirmation` è vero: l'interfaccia mostra la Data Critica e chiede conferma. Nessun
    dato viene salvato (RNF_AF_1).

    400 e 404 come per la creazione."""
    return APIResponse.ok(await service.preview_impact(user.id_user, body))


@router.post(
    "/{rule_id}/preview",
    response_model=APIResponse[RulePreviewRead],
    responses=error_responses(
        {409: "Voce gestita da un obiettivo o da un piano a rate, o saldo iniziale mancante"}
    ),
)
async def preview_amount_change(
    rule_id: int, body: AmountChangePreview, user: CurrentUser, service: Service
):
    """Anteprima della modifica dell'importo di una voce (RF_CF_2): STS e livello di rischio prima
    e dopo, simulati in memoria. Nessun dato viene salvato (RNF_AF_1)."""
    preview = await service.preview_impact(user.id_user, rule_id=rule_id, amount=body.amount)
    return APIResponse.ok(preview)


@router.post("", response_model=APIResponse[RecurringRuleRead], status_code=status.HTTP_201_CREATED)
async def create_rule(
    body: RecurringRuleCreate, user: CurrentUser, service: Service, background: BackgroundTasks
):
    """Crea una voce ricorrente (RF_CF_2): tipo, importo maggiore di zero, categoria compatibile,
    prima occorrenza non nel passato, frequenza settimanale, mensile o annuale ed eventuale data
    di fine. Dopo il salvataggio gli alert vengono ricalcolati (RF_CG_3).

    400 prima occorrenza nel passato, data di fine non successiva o categoria incompatibile; 404
    categoria inesistente; 422 dati malformati.
    """
    rule = await service.create(user.id_user, body)
    background.add_task(refresh_user_alerts, user.id_user)  # RF_CG_3
    return APIResponse.ok(RecurringRuleRead.model_validate(rule))


@router.get("", response_model=APIResponse[list[RecurringRuleRead]])
async def list_rules(
    user: CurrentUser,
    service: Service,
    rule_status: Annotated[RuleStatus | None, Query(alias="status")] = None,
):
    """Voci ricorrenti dell'utente, filtrabili per stato con il parametro `status` (active,
    suspended, terminated) (RF_CF_2).
    """
    rules = await service.list_for_user(user.id_user, rule_status)
    return APIResponse.ok([RecurringRuleRead.model_validate(r) for r in rules])


@router.get("/{rule_id}", response_model=APIResponse[RecurringRuleRead])
async def get_rule(rule_id: int, user: CurrentUser, service: Service):
    """Dettaglio di una voce ricorrente dell'utente (RF_CF_2).

    404 se non esiste o è di un altro utente.
    """
    rule = await service.get(user.id_user, rule_id)
    return APIResponse.ok(RecurringRuleRead.model_validate(rule))


@router.patch("/{rule_id}", response_model=APIResponse[RecurringRuleRead])
async def update_rule(
    rule_id: int,
    body: RecurringRuleUpdate,
    user: CurrentUser,
    service: Service,
    background: BackgroundTasks,
):
    """Modifica una voce ricorrente attiva o sospesa (RF_CF_2); gli alert vengono ricalcolati.

    404 voce inesistente o di un altro utente; 409 se è terminata, gestita da un obiettivo o se
    la modifica toccherebbe occorrenze già registrate.
    """
    rule = await service.update(user.id_user, rule_id, body)
    background.add_task(refresh_user_alerts, user.id_user)  # RF_CG_3
    return APIResponse.ok(RecurringRuleRead.model_validate(rule))


@router.post("/{rule_id}/suspend", response_model=APIResponse[RecurringRuleRead])
async def suspend_rule(
    rule_id: int, user: CurrentUser, service: Service, background: BackgroundTasks
):
    """Sospende una voce ricorrente attiva: le occorrenze non vengono più registrate né proiettate
    (RF_CF_2).

    404 voce inesistente o di un altro utente; 409 se non è attiva.
    """
    rule = await service.suspend(user.id_user, rule_id)
    background.add_task(refresh_user_alerts, user.id_user)  # RF_CG_3
    return APIResponse.ok(RecurringRuleRead.model_validate(rule))


@router.post("/{rule_id}/resume", response_model=APIResponse[RecurringRuleRead])
async def resume_rule(
    rule_id: int, user: CurrentUser, service: Service, background: BackgroundTasks
):
    """Riattiva una voce ricorrente sospesa (RF_CF_2).

    404 voce inesistente o di un altro utente; 409 se non è sospesa.
    """
    rule = await service.resume(user.id_user, rule_id)
    background.add_task(refresh_user_alerts, user.id_user)  # RF_CG_3
    return APIResponse.ok(RecurringRuleRead.model_validate(rule))


@router.delete("/{rule_id}", response_model=APIResponse[None])
async def delete_rule(
    rule_id: int, user: CurrentUser, service: Service, background: BackgroundTasks
):
    """Elimina una voce ricorrente dell'utente (RF_CF_2); le transazioni già registrate restano.

    404 voce inesistente o di un altro utente; 409 se è gestita da un obiettivo di risparmio.
    """
    await service.delete(user.id_user, rule_id)
    background.add_task(refresh_user_alerts, user.id_user)  # RF_CG_3
    return APIResponse.ok(None)
