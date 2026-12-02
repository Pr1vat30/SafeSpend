"""Routes of the AI assistant (SS7): /assistant."""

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
from app.service.assistant import messages as msg
from app.service.assistant.llm import ChatTurn

router = APIRouter(prefix=msg.ASSISTANT_PREFIX, tags=[msg.ASSISTANT_TAG])

ROME = ZoneInfo("Europe/Rome")  # the day of calculation is Italian time (RNF_AF_6)


@router.post("/messages", response_model=APIResponse[AssistantReplyRead])
async def send_message(
    body: AssistantMessageRequest, user: CurrentUser, service: AssistantServiceDep
):
    """RF_PRE_5: answers a question on balance, STS, deadlines or the sustainability of an
    expense. `context` holds the previous turns of the chat (nothing is stored on the server).
    403 without the AI consent (RNF_PV_2). The computed values are in `values`, apart from
    `text`."""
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
