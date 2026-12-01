"""GeminiAdapter (RNF_IN_1, RNF_AF_4) on the real SDK types, without network: the client call
is replaced with canned `GenerateContentResponse`s.

Category Partition specification (RNF_OP_1) of `GeminiChatSession.send_message` /
`send_function_results`:

Environment
  API key        configured | missing [error]
  Gemini reply   function call, then text with a hidden thought | API error [error]
                 | no candidates [error]

Test frames
  TF01 function call and final text: history, thought signature, config of the request
  TF02 API error or empty response [error] → ModelUnavailableError (fallback, RNF_AF_4)
  TF03 missing API key [error] → ModelUnavailableError, no request sent
"""

import pytest
from google.genai import types

from app.service.assistant.gemini_adapter import GeminiAdapter
from app.service.assistant.llm import ChatTurn, FunctionResult, ModelUnavailableError
from app.service.assistant.tools import TOOL_SPECS


def response(*parts: types.Part) -> types.GenerateContentResponse:
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=list(parts)))]
    )


def adapter_with(monkeypatch, *replies) -> tuple[GeminiAdapter, list]:
    adapter = GeminiAdapter("test-key", "gemini-test", 10, "minimal")
    sent = []

    async def generate_content(*, model, contents, config):
        sent.append((model, list(contents), config))
        reply = replies[len(sent) - 1]
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(adapter._client.aio.models, "generate_content", generate_content)
    return adapter, sent


async def test_tf01_function_calling_round_trip(monkeypatch):
    call_part = types.Part(
        function_call=types.FunctionCall(id="c1", name="simulate_expense", args={"amount": 600}),
        thought_signature=b"sig",
    )
    adapter, sent = adapter_with(
        monkeypatch,
        response(call_part),
        response(types.Part(text="pensiero", thought=True), types.Part(text=" Risposta. ")),
    )
    chat = adapter.start_chat("istruzioni", [ChatTurn("assistant", "Ciao!")], TOOL_SPECS)

    turn = await chat.send_message("Posso spendere 600 €?")
    assert [(c.name, c.args, c.call_id) for c in turn.function_calls] == [
        ("simulate_expense", {"amount": 600}, "c1")
    ]

    final = await chat.send_function_results(
        [FunctionResult(call=turn.function_calls[0], payload={"minimum_balance": "180.00"})]
    )
    assert final.text == "Risposta."  # thoughts are never shown
    assert final.function_calls == ()

    model, contents, config = sent[1]
    assert model == "gemini-test"
    assert [c.role for c in contents] == ["model", "user", "model", "user"]
    assert contents[2].parts[0].thought_signature == b"sig"  # model content kept verbatim
    assert contents[3].parts[0].function_response.response == {"minimum_balance": "180.00"}
    assert contents[3].parts[0].function_response.id == "c1"
    assert config.automatic_function_calling.disable is True
    assert config.temperature == 0
    assert config.thinking_config.thinking_level == types.ThinkingLevel.MINIMAL
    assert [f.name for f in config.tools[0].function_declarations] == [t.name for t in TOOL_SPECS]


@pytest.mark.parametrize(
    "reply",
    [RuntimeError("503 UNAVAILABLE"), types.GenerateContentResponse(candidates=[])],
    ids=["api-error", "empty-response"],
)
async def test_tf02_failures_become_model_unavailable(monkeypatch, reply):
    adapter, _ = adapter_with(monkeypatch, reply)
    with pytest.raises(ModelUnavailableError):
        await adapter.start_chat("i", [], TOOL_SPECS).send_message("ciao")


async def test_tf03_missing_api_key_is_model_unavailable():
    chat = GeminiAdapter("", "gemini-test", 10).start_chat("i", [], TOOL_SPECS)
    with pytest.raises(ModelUnavailableError):
        await chat.send_message("ciao")
