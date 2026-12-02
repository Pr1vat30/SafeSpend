from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter

from app.api.controller.dashboard.dependencies import DashboardServiceDep
from app.api.controller.profile.dependencies import CurrentUser
from app.api.dto.common.response import APIResponse
from app.api.dto.dashboard.schema import DashboardRead
from app.service.dashboard import messages as msg

router = APIRouter(prefix=msg.DASHBOARD_PREFIX, tags=[msg.DASHBOARD_TAG])


@router.get("", response_model=APIResponse[DashboardRead])
async def get_dashboard(user: CurrentUser, service: DashboardServiceDep):
    """Restituisce la dashboard finanziaria dell'utente autenticato (RF_CG_2)."""
    today = datetime.now(ZoneInfo("Europe/Rome")).date()
    dashboard = await service.get_dashboard(id_user=user.id_user, as_of=today)
    return APIResponse.ok(dashboard)
