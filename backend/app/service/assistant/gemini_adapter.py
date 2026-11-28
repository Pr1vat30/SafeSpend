"""The only module that talks to Google Gemini API (RNF_IN_1, Adapter Pattern).

Automatic function calling is disabled: the backend runs every function itself, on the
authenticated user's data, and decides what goes back to the model (RNF_PV_1). The model's
own contents are kept verbatim in the history, because newer Gemini models need their thought
signatures back to continue a function-calling exchange.
"""

from collections.abc import Sequence

from google import genai
from google.genai import types

from app.config.logging import get_logger
from app.service.assistant.llm import (
    ChatTurn,
    FunctionCall,
    FunctionResult,
    ModelTurn,
    ModelUnavailableError,
    ToolSpec,
)

logger = get_logger(__name__)

_ROLES = {"user": "user", "assistant": "model"}


class GeminiAdapter:
    def __init__(
        self, api_key: str, model: str, timeout_seconds: float, thinking_level: str | None = None
    ):
        # One client per process: it reuses the HTTP connections across requests.
        self._client = (
            genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(timeout=int(timeout_seconds * 1000)),
            )
            if api_key
            else None
        )
        self._model = model
        # Less reasoning, faster answers (RNF_PR_2): the model only picks functions and explains.
        self._thinking = (
            types.ThinkingConfig(thinking_level=types.ThinkingLevel(thinking_level.upper()))
            if thinking_level
            else None
        )

    def start_chat(
        self, system_instruction: str, history: Sequence[ChatTurn], tools: Sequence[ToolSpec]
    ) -> "GeminiChatSession":
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0,
            thinking_config=self._thinking,
            tools=[
                types.Tool(
                    function_declarations=[
                        types.FunctionDeclaration(
                            name=tool.name,
                            description=tool.description,
                            parameters_json_schema=tool.parameters,
                        )
                        for tool in tools
                    ]
                )
            ],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        contents = [
            types.Content(role=_ROLES[turn.role], parts=[types.Part(text=turn.text)])
            for turn in history
        ]
        return GeminiChatSession(self._client, self._model, config, contents)


class GeminiChatSession:
    def __init__(
        self,
        client: genai.Client | None,
        model: str,
        config: types.GenerateContentConfig,
        contents: list[types.Content],
    ):
        self._client = client
        self._model = model
        self._config = config
        self._contents = contents

    async def send_message(self, text: str) -> ModelTurn:
        return await self._send(types.Content(role="user", parts=[types.Part(text=text)]))

    async def send_function_results(self, results: Sequence[FunctionResult]) -> ModelTurn:
        parts = [
            types.Part(
                function_response=types.FunctionResponse(
                    id=result.call.call_id, name=result.call.name, response=result.payload
                )
            )
            for result in results
        ]
        return await self._send(types.Content(role="user", parts=parts))

    async def _send(self, content: types.Content) -> ModelTurn:
        if self._client is None:
            raise ModelUnavailableError("GEMINI_API_KEY non configurata")
        self._contents.append(content)
        try:
            response = await self._client.aio.models.generate_content(
                model=self._model, contents=self._contents, config=self._config
            )
        except Exception as exc:  # any failure of the external service → fallback (RNF_AF_4)
            logger.warning("Gemini API error: %s", exc)
            raise ModelUnavailableError(str(exc)) from exc

        candidate = response.candidates[0] if response.candidates else None
        if candidate is None or candidate.content is None or not candidate.content.parts:
            raise ModelUnavailableError("Risposta vuota da Gemini")
        self._contents.append(candidate.content)

        calls = tuple(
            FunctionCall(
                name=part.function_call.name or "",
                args=dict(part.function_call.args or {}),
                call_id=part.function_call.id,
            )
            for part in candidate.content.parts
            if part.function_call is not None
        )
        text = "".join(
            part.text for part in candidate.content.parts if part.text and not part.thought
        )
        return ModelTurn(text=text.strip(), function_calls=calls)
