"""Routes of SS6, What-if simulation (UC_RF_PRE_2): /simulation."""

from datetime import date, datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends

from app.api.controller.profile.dependencies import CurrentUser
from app.api.dto.common.response import APIResponse
from app.api.dto.simulation.schema import SimulationContextRead, SimulationRead, SimulationRequest
from app.core.dependencies import DbSession
from app.dao.cashflow.cashflow_dao import CashFlowDAO
from app.dao.simulation.simulation_dao import SimulationDAO
from app.service.simulation import messages as msg
from app.service.simulation.whatif_simulator import WhatIfSimulator

router = APIRouter(prefix=msg.SIMULATION_PREFIX, tags=[msg.SIMULATION_TAG])


def get_whatif_simulator(db: DbSession) -> WhatIfSimulator:
    return WhatIfSimulator(CashFlowDAO(db), SimulationDAO(db))


Simulator = Annotated[WhatIfSimulator, Depends(get_whatif_simulator)]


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
