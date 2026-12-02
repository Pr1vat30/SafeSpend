"""Model-agnostic port between the assistant and the language model (RNF_IN_1).

The service depends only on these types; `GeminiAdapter` is the single implementation that
talks to Google Gemini API, so the model can be replaced without touching the other modules.
`FunctionCall` and `FunctionResult` are the in-memory entities of the RAD (UC_RF_PRE_5).
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol


@dataclass(frozen=True, slots=True)
class ChatTurn:
    """A previous message of the conversation, kept by the client (SDD §4.7 `context`)."""

    role: Literal["user", "assistant"]
    text: str


@dataclass(frozen=True, slots=True)
class ToolSpec:
    """A backend function the model may ask to run: name, description, JSON schema of its args."""

    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(frozen=True, slots=True)
class FunctionCall:
    """Request of the model to run a backend function (RAD entity, in memory)."""

    name: str
    args: dict[str, Any]
    call_id: str | None = None


@dataclass(frozen=True, slots=True)
class DisplayValue:
    """A computed value for the box shown apart from the generated text (RF_PRE_5)."""

    key: str
    label: str
    value: str


@dataclass(frozen=True, slots=True)
class FunctionResult:
    """Result returned to the model (RAD entity, in memory).

    `payload` holds only aggregated values (RNF_PV_1) and is the reference of the value check
    (RNF_AF_7); `display` is what the user sees in the values box.
    """

    call: FunctionCall
    payload: dict[str, Any]
    display: tuple[DisplayValue, ...] = field(default=())


@dataclass(frozen=True, slots=True)
class ModelTurn:
    """One answer of the model: either function calls to run or the final text."""

    text: str = ""
    function_calls: tuple[FunctionCall, ...] = ()


class ModelUnavailableError(Exception):
    """The model is unreachable, answered with an error or is not configured (RNF_AF_4)."""


class ChatSession(Protocol):
    async def send_message(self, text: str) -> ModelTurn: ...

    async def send_function_results(self, results: Sequence[FunctionResult]) -> ModelTurn: ...


class LanguageModel(Protocol):
    def start_chat(
        self, system_instruction: str, history: Sequence[ChatTurn], tools: Sequence[ToolSpec]
    ) -> ChatSession: ...
