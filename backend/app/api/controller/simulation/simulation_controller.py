"""Routes of SS6: What-if simulation (UC_RF_PRE_2) and Alternative Simulator (UC_RF_PRE_3),
under /simulation. Controllers hold no business logic."""

from datetime import date, datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, BackgroundTasks, Depends, status

from app.api.controller.profile.dependencies import CurrentUser
from app.api.dto.common.response import APIResponse
from app.api.dto.simulation.schema import (
    AlternativesRead,
    AlternativesRequest,
    AppliedOptionRead,
    ApplyOptionRequest,
    SimulationContextRead,
    SimulationRead,
    SimulationRequest,
)
from app.core.dependencies import DbSession
from app.dao.cashflow.cashflow_dao import CashFlowDAO
from app.dao.planned_transaction.planned_transaction_dao import PlannedTransactionDAO
from app.dao.recurring_rule.recurring_rule_dao import RecurringRuleDAO
from app.dao.simulation.simulation_dao import SimulationDAO
from app.service.alert.alert_job import refresh_user_alerts
from app.service.planned_transaction.planned_transaction_service import (
    PlannedTransactionService,
)
from app.service.recurring_rule.recurring_rule_service import RecurringRuleService
from app.service.simulation import messages as msg
from app.service.simulation.alternative_simulator import AlternativeSimulator
from app.service.simulation.whatif_simulator import WhatIfSimulator

router = APIRouter(prefix=msg.SIMULATION_PREFIX, tags=[msg.SIMULATION_TAG])


def get_whatif_simulator(db: DbSession) -> WhatIfSimulator:
    return WhatIfSimulator(CashFlowDAO(db), SimulationDAO(db))


def get_alternative_simulator(db: DbSession) -> AlternativeSimulator:
    return AlternativeSimulator(
        CashFlowDAO(db),
        get_whatif_simulator(db),
        PlannedTransactionService(PlannedTransactionDAO(db)),
        RecurringRuleService(RecurringRuleDAO(db)),
    )


Simulator = Annotated[WhatIfSimulator, Depends(get_whatif_simulator)]
Alternatives = Annotated[AlternativeSimulator, Depends(get_alternative_simulator)]


def today_rome() -> date:
    """The day of the calculation is defined in Europe/Rome (RNF_AF_6)."""
    return datetime.now(ZoneInfo("Europe/Rome")).date()


@router.get("", response_model=APIResponse[SimulationContextRead])
async def get_simulation_context(user: CurrentUser, simulator: Simulator):
    """UC_RF_PRE_2, step 2: data shown in the simulation form (balance, STS, Safety Buffer,
    first and last date allowed). 409 if the initial balance has not been entered."""
    return APIResponse.ok(await simulator.get_context(user.id_user, today_rome()))


@router.post("/what-if", response_model=APIResponse[SimulationRead])
async def simulate_expense(body: SimulationRequest, user: CurrentUser, simulator: Simulator):
    """RF_PRE_2, RF_PRE_4: projection with and without a hypothetical expense, Saldo Minimo,
    Data Critica, residual STS and risk level. Nothing is saved (RNF_AF_1).

    422 invalid amount or date outside the horizon, 404 category not found, 409 initial balance
    missing."""
    result = await simulator.submit_simulation(user.id_user, body, today_rome())
    return APIResponse.ok(result, message=msg.SIMULATION_DONE)


@router.post("/alternatives", response_model=APIResponse[AlternativesRead])
async def compare_alternatives(
    body: AlternativesRequest, user: CurrentUser, simulator: Alternatives
):
    """RF_PRE_3: immediate, postponed and installment payment of the same expense, each with
    risk level, Saldo Minimo, Data Critica, total cost and installments already active in the
    month; `best_mode` has the highest Saldo Minimo. Nothing is saved (RNF_AF_1).

    422 invalid parameters (4.a1), 404 category not found, 409 initial balance missing."""
    result = await simulator.compare_alternatives(user.id_user, body, today_rome())
    return APIResponse.ok(result, message=msg.ALTERNATIVES_DONE)


@router.post(
    "/alternatives/apply",
    response_model=APIResponse[AppliedOptionRead],
    status_code=status.HTTP_201_CREATED,
)
async def apply_alternative(
    body: ApplyOptionRequest,
    user: CurrentUser,
    simulator: Alternatives,
    background: BackgroundTasks,
):
    """UC_RF_PRE_3, step 10 (RF_CF_6): save the chosen mode as a planned expense or as a
    recurring rule of installments with an end date; STS and alerts are then recalculated."""
    applied = await simulator.apply_option(user.id_user, body, today_rome())
    background.add_task(refresh_user_alerts, user.id_user)  # RF_CG_3
    return APIResponse.ok(applied, message=msg.OPTION_APPLIED)
