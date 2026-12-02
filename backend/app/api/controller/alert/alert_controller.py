"""Routes of the alerts (RF_CG_3). Controllers hold no business logic."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.controller.profile.dependencies import CurrentUser
from app.api.dto.alert.schema import AlertRead
from app.api.dto.common.response import APIResponse
from app.core.dependencies import DbSession
from app.dao.alert.alert_dao import AlertDAO
from app.service.alert import messages as msg
from app.service.alert.alert_service import AlertService

router = APIRouter(prefix=msg.ALERT_PREFIX, tags=[msg.ALERT_TAG])


def get_alert_service(db: DbSession) -> AlertService:
    return AlertService(AlertDAO(db))


Service = Annotated[AlertService, Depends(get_alert_service)]


@router.get("", response_model=APIResponse[list[AlertRead]])
async def list_alerts(user: CurrentUser, service: Service):
    """Alert aperti (attivi o letti) dell'utente, mostrati in dashboard (RF_CG_3)."""
    alerts = await service.list_for_dashboard(user.id_user)
    return APIResponse.ok([AlertRead.model_validate(a) for a in alerts])


@router.post("/{alert_id}/read", response_model=APIResponse[AlertRead])
async def mark_alert_read(alert_id: int, user: CurrentUser, service: Service):
    """Segna come letto un alert dell'utente (RF_CG_3): l'alert resta visibile finché la condizione
    è vera.

    404 se l'alert non esiste o è di un altro utente; 409 se è già risolto.
    """
    alert = await service.mark_read(user.id_user, alert_id)
    return APIResponse.ok(AlertRead.model_validate(alert))
