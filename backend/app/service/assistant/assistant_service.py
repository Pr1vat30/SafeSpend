"""AssistantService (SS7): the AiAssistantController of the RAD (RF_PRE_5, UC_RF_PRE_5).

SDD 4.7: `process_message` (processMessage) and `interpret_response` (interpretResponse).

Flow of one message:
1. consent check (RNF_PV_2);
2. the question, with the previous turns sent by the client (`context`, nothing is stored on
   the server), goes to the model with the list of functions (RNF_PV_1);
3. Function Calling loop: the backend runs the requested functions on the user's data;
4. the final text is checked against the function results (RNF_AF_7).
Standard replies: out of scope (RF_PRE_5), model unavailable or slower than the timeout
(RNF_AF_4), unverified values (RNF_AF_7); the last two carry the engine's values.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from app.config.logging import get_logger
from app.dao.profile.profile_dao import FinancialProfileDAO
from app.service.assistant import messages as msg
from app.service.assistant.exceptions import ConsentRequiredError
from app.service.assistant.financial_data import FinancialData
from app.service.assistant.llm import (
    ChatTurn,
    DisplayValue,
    FunctionResult,
    LanguageModel,
    ModelUnavailableError,
)
from app.service.assistant.tools import AssistantTools
from app.service.assistant.value_check import AllowedValues, unverified_values

logger = get_logger(__name__)

# Rounds of function calls per message: enough for "situation + simulation + alternatives".
MAX_FUNCTION_ROUNDS = 4

OUTCOME_ANSWER = "answer"
OUTCOME_OUT_OF_SCOPE = "out_of_scope"
OUTCOME_UNAVAILABLE = "unavailable"
OUTCOME_UNVERIFIED = "unverified"

UNAVAILABLE_KEYS = frozenset({"safe_to_spend", "risk_level"})


@dataclass(frozen=True, slots=True)
class AssistantReply:
    text: str
    values: tuple[DisplayValue, ...]
    outcome: str
    disclaimer: str = msg.DISCLAIMER


class _TooManyRounds(Exception):
    pass


class AssistantService:
    def __init__(
        self,
        model: LanguageModel,
        financial_data: FinancialData,
        profiles: FinancialProfileDAO,
        timeout_seconds: float,
    ):
        self.model = model
        self.financial_data = financial_data
        self.profiles = profiles
        self.timeout_seconds = timeout_seconds

    async def process_message(
        self, id_user: int, text: str, context: Sequence[ChatTurn], today: date
    ) -> AssistantReply:
        profile = await self.profiles.get(id_user)
        if profile is None or not profile.ai_consent:
            raise ConsentRequiredError(msg.CONSENT_REQUIRED)

        tools = AssistantTools(self.financial_data, id_user, today)
        results: list[FunctionResult] = []
        try:
            answer = await self._converse(tools, text, context, today, results)
        except (ModelUnavailableError, TimeoutError, _TooManyRounds) as exc:
            logger.warning("Assistant fallback for user %s: %r", id_user, exc)
            reply = await self._standard_reply(
                tools, OUTCOME_UNAVAILABLE, msg.UNAVAILABLE, msg.UNAVAILABLE_NO_VALUES
            )
            # RNF_AF_4: the unavailability message carries current STS and risk level.
            values = tuple(v for v in reply.values if v.key in UNAVAILABLE_KEYS)
            return AssistantReply(text=reply.text, values=values, outcome=reply.outcome)

        return await self.interpret_response(answer, results, tools)

    async def interpret_response(
        self, answer: str, results: Sequence[FunctionResult], tools: AssistantTools
    ) -> AssistantReply:
        """SDD 4.7 interpretResponse: turn the model's final text into the reply for the user.

        Out-of-scope questions get the standard message (RF_PRE_5); a text with numbers that do
        not come from the function results is replaced by the standard reply with the engine's
        values (RNF_AF_7); otherwise the text is shown with the values box.
        """
        if answer.strip(" .\"'").upper() == msg.OUT_OF_SCOPE_MARKER:
            return AssistantReply(text=msg.OUT_OF_SCOPE, values=(), outcome=OUTCOME_OUT_OF_SCOPE)

        valid = [r for r in results if "error" not in r.payload]
        wrong = unverified_values(answer, AllowedValues(r.payload for r in valid))
        if wrong or not answer:
            logger.info("Assistant answer replaced, values not in the results: %s", wrong)
            return await self._standard_reply(
                tools, OUTCOME_UNVERIFIED, msg.UNVERIFIED, msg.UNVERIFIED_NO_VALUES, valid
            )
        return AssistantReply(text=answer, values=_merge(valid), outcome=OUTCOME_ANSWER)

    async def _converse(
        self,
        tools: AssistantTools,
        text: str,
        context: Sequence[ChatTurn],
        today: date,
        results: list[FunctionResult],
    ) -> str:
        """Runs the Function Calling loop and returns the final text of the model.

        One deadline for all the model calls of the message (RNF_AF_4). It never interrupts a
        function: cancelling a query halfway would leave the database session unusable for the
        standard reply."""
        deadline = asyncio.get_running_loop().time() + self.timeout_seconds
        chat = self.model.start_chat(
            msg.SYSTEM_INSTRUCTION.format(today=today.isoformat()), context, tools.specs
        )
        async with asyncio.timeout_at(deadline):
            turn = await chat.send(text)
        for _ in range(MAX_FUNCTION_ROUNDS):
            if not turn.function_calls:
                return turn.text
            # Sequential on purpose: the functions share the request's database session.
            round_results = [await tools.run(call) for call in turn.function_calls]
            results.extend(round_results)
            async with asyncio.timeout_at(deadline):
                turn = await chat.send_result(round_results)
        if turn.function_calls:
            raise _TooManyRounds
        return turn.text

    async def _standard_reply(
        self,
        tools: AssistantTools,
        outcome: str,
        text: str,
        text_no_values: str,
        results: Sequence[FunctionResult] = (),
    ) -> AssistantReply:
        """Standard text with the engine's values: those already computed, or current STS and
        risk (RNF_AF_4, RNF_AF_7). Without values (engine unavailable) only the text."""
        if not results:
            current = await tools.current_situation()
            results = [current] if current else []
        values = _merge(results)
        return AssistantReply(
            text=text if values else text_no_values, values=values, outcome=outcome
        )


def _merge(results: Sequence[FunctionResult]) -> tuple[DisplayValue, ...]:
    """Display values of all results, without repeating the same label (last result wins)."""
    merged: dict[str, DisplayValue] = {}
    for result in results:
        for value in result.display:
            merged.pop(value.label, None)
            merged[value.label] = value
    return tuple(merged.values())
