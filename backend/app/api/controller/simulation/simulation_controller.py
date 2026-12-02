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
from app.core.openapi import error_responses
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


@router.post(
    "/alternatives",
    response_model=APIResponse[AlternativesRead],
    responses=error_responses(
        {
            404: "Categoria inesistente, di un altro utente o non di uscita",
            409: "Saldo iniziale non ancora inserito",
        }
    ),
)
async def compare_alternatives(
    body: AlternativesRequest, user: CurrentUser, simulator: Alternatives
):
    """Confronta il pagamento immediato, posticipato (a una data o alla prossima entrata) e a rate
    (2–24, con il TAEG indicato) della stessa spesa (RF_PRE_3): per ognuno livello di rischio,
    Saldo Minimo, Data Critica, costo totale e rate già attive nel mese. `best_mode` è la
    modalità con il Saldo Minimo più alto. Nessun dato viene salvato (RNF_AF_1).

    422 parametri non validi."""
    result = await simulator.compare_alternatives(user.id_user, body, today_rome())
    return APIResponse.ok(result, message=msg.ALTERNATIVES_DONE)


@router.post(
    "/alternatives/apply",
    response_model=APIResponse[AppliedOptionRead],
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(
        {
            404: "Categoria inesistente, di un altro utente o non di uscita",
            409: "Saldo iniziale non ancora inserito",
        }
    ),
)
async def apply_alternative(
    body: ApplyOptionRequest,
    user: CurrentUser,
    simulator: Alternatives,
    background: BackgroundTasks,
):
    """Applica la modalità scelta (UC_RF_PRE_3, passo 10): la salva come spesa pianificata o come
    voce ricorrente a rate con data di fine (RF_CF_6); STS e alert vengono ricalcolati."""
    applied = await simulator.apply_option(user.id_user, body, today_rome())
    background.add_task(refresh_user_alerts, user.id_user)  # RF_CG_3
    return APIResponse.ok(applied, message=msg.OPTION_APPLIED)
