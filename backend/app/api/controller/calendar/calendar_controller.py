"""Routes of the income/expense calendar (RF_CG_1). Controllers hold no business logic."""

from datetime import date, datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query

from app.api.controller.profile.dependencies import CurrentUser
from app.api.dto.calendar.schema import CalendarMonth
from app.api.dto.common.response import APIResponse
from app.core.dependencies import DbSession
from app.dao.cashflow.cashflow_dao import CashFlowDAO
from app.dao.planned_transaction.planned_transaction_dao import PlannedTransactionDAO
from app.dao.profile.profile_dao import FinancialProfileDAO
from app.dao.recurring_rule.recurring_rule_dao import RecurringRuleDAO
from app.dao.transaction.category_dao import CategoryDAO
from app.service.calendar import messages as msg
from app.service.calendar.calendar_service import CalendarService
from app.service.cashflow.cashflow_service import CashFlowService

router = APIRouter(prefix=msg.CALENDAR_PREFIX, tags=[msg.CALENDAR_TAG])

# Year from 1000: `date` has no year 0, so "0000-05" would otherwise fail with a 500.
MONTH_PATTERN = r"^[1-9]\d{3}-(0[1-9]|1[0-2])$"


def get_calendar_service(db: DbSession) -> CalendarService:
    return CalendarService(
        RecurringRuleDAO(db),
        PlannedTransactionDAO(db),
        CategoryDAO(db),
        FinancialProfileDAO(db),
        CashFlowService(CashFlowDAO(db)),
    )


def today_rome() -> date:
    """The day of the calculation is defined in Europe/Rome (RNF_AF_6), as in the dashboard."""
    return datetime.now(ZoneInfo("Europe/Rome")).date()


Service = Annotated[CalendarService, Depends(get_calendar_service)]


@router.get("", response_model=APIResponse[CalendarMonth])
async def get_calendar(
    service: Service,
    user: CurrentUser,
    month: Annotated[str, Query(pattern=MONTH_PATTERN, description="Month as YYYY-MM")],
):
    """Calendario del mese (RF_CG_1): per ogni giorno nell'orizzonte della proiezione le
    occorrenze delle voci ricorrenti, i movimenti pianificati e gli accantonamenti degli
    obiettivi, con i totali e il saldo previsto a fine giornata."""
    year, month_number = (int(part) for part in month.split("-"))
    return APIResponse.ok(
        await service.get_calendar(user.id_user, year, month_number, as_of=today_rome())
    )
