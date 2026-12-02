"""Routes of SS6, What-if simulation (UC_RF_PRE_2): /simulation."""

from datetime import date, datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends

from app.api.controller.profile.dependencies import CurrentUser
from app.api.dto.common.response import APIResponse
from app.api.dto.simulation.schema import SimulationContextRead, SimulationRead, SimulationRequest
from app.core.dependencies import DbSession
from app.core.openapi import error_responses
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


@router.get(
    "",
    response_model=APIResponse[SimulationContextRead],
    responses=error_responses({409: "Saldo iniziale non ancora inserito"}),
)
async def get_simulation_context(user: CurrentUser, simulator: Simulator):
    """Dati del modulo di simulazione (UC_RF_PRE_2, passo 2): saldo riconciliato, STS, Safety
    Buffer, prima e ultima data ammesse per la spesa e avviso di non consulenza.
    """
    return APIResponse.ok(await simulator.get_context(user.id_user, today_rome()))


@router.post(
    "/what-if",
    response_model=APIResponse[SimulationRead],
    responses=error_responses(
        {
            404: "Categoria inesistente, di un altro utente o non di uscita",
            409: "Saldo iniziale non ancora inserito",
        }
    ),
)
async def simulate_expense(body: SimulationRequest, user: CurrentUser, simulator: Simulator):
    """Simula una spesa ipotetica (RF_PRE_2, RF_PRE_4): proiezione con e senza la spesa,
    Saldo Minimo, Data Critica, STS residuo e livello di rischio. `suggest_alternatives` è vero
    con esito Attenzione o Critico. Nessun dato viene salvato (RNF_AF_1).

    422 importo non maggiore di zero o data fuori dall'orizzonte.
    """
    result = await simulator.submit_simulation(user.id_user, body, today_rome())
    return APIResponse.ok(result, message=msg.SIMULATION_DONE)
