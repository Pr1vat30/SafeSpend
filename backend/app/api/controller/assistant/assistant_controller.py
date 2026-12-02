"""Routes of the AI assistant (SS7, RF_PRE_5): /assistant. Controllers hold no business logic."""

from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter

from app.api.controller.assistant.dependencies import AssistantServiceDep
from app.api.controller.profile.dependencies import CurrentUser
from app.api.dto.assistant.schema import (
    AssistantMessageRequest,
    AssistantReplyRead,
    CalculatedValue,
)
from app.api.dto.common.response import APIResponse
from app.core.openapi import error_responses
from app.service.assistant import messages as msg
from app.service.assistant.llm import ChatTurn

router = APIRouter(prefix=msg.ASSISTANT_PREFIX, tags=[msg.ASSISTANT_TAG])

ROME = ZoneInfo("Europe/Rome")  # the day of calculation is Italian time (RNF_AF_6)


@router.post(
    "/messages",
    response_model=APIResponse[AssistantReplyRead],
    responses=error_responses({403: "Consenso all'assistente non attivato"}),
)
async def send_message(
    body: AssistantMessageRequest, user: CurrentUser, service: AssistantServiceDep
):
    """Risponde a una domanda su saldo, STS, scadenze o sostenibilità di una spesa (RF_PRE_5).
    I valori numerici vengono solo dalle funzioni del backend (situazione, simulazione e
    confronto delle alternative) e sono in `values`, separati dal testo. `context` contiene i
    messaggi precedenti della chat: il server non conserva la conversazione. Se Gemini non è
    disponibile risponde con i valori calcolati e un messaggio standard (RNF_AF_4).

    403 senza consenso all'assistente (RNF_PV_2)."""
    reply = await service.process_message(
        user.id_user,
        body.text,
        [ChatTurn(role=turn.role, text=turn.text) for turn in body.context],
        today=datetime.now(ROME).date(),
    )
    return APIResponse.ok(
        AssistantReplyRead(
            text=reply.text,
            values=[CalculatedValue(key=v.key, label=v.label, value=v.value) for v in reply.values],
            outcome=reply.outcome,
            disclaimer=reply.disclaimer,
        )
    )
