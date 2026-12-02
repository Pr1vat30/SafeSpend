"""DTOs of SS7 (AI assistant): POST /assistant/messages."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Previous turns the client sends back (SDD §4.7 `context`): the conversation is kept by the
# chat, never stored on the server. Bounded to limit what reaches Gemini (RNF_PV_1, RNF_PR_2).
MAX_CONTEXT_TURNS = 10
MAX_QUESTION_LENGTH = 500
MAX_TURN_LENGTH = 2000


class ChatTurnIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)  # "   " is empty → 422

    role: Literal["user", "assistant"]
    text: str = Field(min_length=1, max_length=MAX_TURN_LENGTH)


class AssistantMessageRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    text: str = Field(min_length=1, max_length=MAX_QUESTION_LENGTH)
    context: list[ChatTurnIn] = Field(default_factory=list, max_length=MAX_CONTEXT_TURNS)


class CalculatedValue(BaseModel):
    """A value of the box shown apart from the text (RF_PRE_5), already formatted."""

    key: str
    label: str
    value: str


class AssistantReplyRead(BaseModel):
    text: str
    values: list[CalculatedValue]
    outcome: Literal["answer", "out_of_scope", "unavailable", "unverified"]
    disclaimer: str
