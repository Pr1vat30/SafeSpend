"""Routes of the financial profile (SS1): /profile."""

from fastapi import APIRouter
from fastapi.responses import Response

from app.api.controller.profile.dependencies import CurrentUser, ProfileServiceDep
from app.api.dto.common.response import APIResponse
from app.api.dto.profile.schema import (
    DeleteAccountRequest,
    InitialSetupRequest,
    ProfileRead,
    ProfileUpdate,
)
from app.core.openapi import error_responses
from app.service.profile import messages as msg

router = APIRouter(prefix=msg.PROFILE_PREFIX, tags=[msg.PROFILE_TAG])


@router.get(
    "",
    response_model=APIResponse[ProfileRead],
    responses=error_responses({404: "Profilo finanziario non trovato"}),
)
async def get_profile(user: CurrentUser, service: ProfileServiceDep):
    """Dati dell'account, profilo finanziario e `setup_completed`: falso finché non è stato
    inserito il saldo iniziale (RF_AUT_5).
    """
    return APIResponse.ok(await service.get_profile(user))


@router.post(
    "/setup",
    response_model=APIResponse[ProfileRead],
    responses=error_responses({409: "Il saldo iniziale è già stato inserito"}),
)
async def initial_setup(body: InitialSetupRequest, user: CurrentUser, service: ProfileServiceDep):
    """Configurazione iniziale al primo accesso (RF_AUT_5): saldo attuale, Safety Buffer e stima
    mensile facoltativa delle spese variabili. Si esegue una sola volta.
    """
    return APIResponse.ok(await service.initial_setup(user, body), message=msg.SETUP_COMPLETED)


@router.patch("", response_model=APIResponse[ProfileRead])
async def update_profile(body: ProfileUpdate, user: CurrentUser, service: ProfileServiceDep):
    """Modifica parziale del profilo: Safety Buffer (RF_CF_3), stima delle spese variabili
    (RF_PRE_1), orizzonte di 30, 60 o 90 giorni (RF_CF_5), consenso all'assistente AI (RNF_PV_2).
    Vengono modificati solo i campi inviati.

    409 se il nuovo Safety Buffer porta lo STS a zero e `confirm_zero_sts` è falso: dopo la
    conferma dell'utente si ripete la richiesta con `confirm_zero_sts` vero.
    """
    profile = await service.update_profile(user, body.changes(), body.confirm_zero_sts)
    return APIResponse.ok(profile, message=msg.PROFILE_UPDATED)


@router.get(
    "/export",
    response_class=Response,
    responses={200: {"content": {"text/csv": {}}, "description": "File CSV dei dati"}},
)
async def export_data(user: CurrentUser, service: ProfileServiceDep):
    """Scarica in un file CSV tutti i dati dell'utente (RNF_PV_3)."""
    content = await service.export_csv(user)
    return Response(
        content="﻿" + content,  # BOM: Excel opens UTF-8 accents correctly
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="safespend_dati.csv"'},
    )


@router.delete(
    "",
    response_model=APIResponse[None],
    responses=error_responses({401: "Token non valido oppure password di conferma errata"}),
)
async def delete_account(body: DeleteAccountRequest, user: CurrentUser, service: ProfileServiceDep):
    """Cancella definitivamente l'account e tutti i dati personali e finanziari, dopo la
    conferma con la password (RF_AUT_4).
    """
    await service.delete_account(user, body.password)
    return APIResponse.ok(message=msg.ACCOUNT_DELETED)
