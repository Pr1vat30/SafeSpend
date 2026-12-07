"""AIAssistantController logic (RF_PRE_5, UC_RF_PRE_5, RNF_AF_4, RNF_AF_7, RNF_PV_2).

Category Partition specification (RNF_OP_1) of `AssistantService.process_message(text, context)`
(SDD §4.7 `processMessage`); the model is replaced by a scripted stub (`FakeModel`):

Parameters
  context         empty | previous turns
Environment
  consent         given [property Consent] | revoked [error] | no financial profile [error]
  model answer    function calls then text [if Consent] [property Calls]
                  | text without numbers [if Consent]
                  | text with numbers, no call [if Consent] [property Unverified]
                  | empty text [single] | out-of-scope marker (variants) [single]
                  | error [property Down] | slower than the deadline [property Down]
                  | endless function calls [property Down]
  value check     values in the results [if Calls] | values not in the results [if Calls]
  engine          available | not available [if Down] | not available [if Calls]

Test frames
  TF01 consent, calls, values in results, engine available (SC_RF_PRE_5)
  TF02–03 revoked consent / no profile [error]
  TF04 previous turns, text without numbers (UC_RF_PRE_5 3.a: missing data)
  TF05 out of scope [single]
  TF06 calls, values not in the results → standard text with the engine values
  TF07 text with numbers and no call → standard text with the current situation
  TF08 empty text [single]
  TF09–11 model down (error, deadline, endless calls) → current STS and risk
  TF12 model down and engine not available → message only
  TF13 calls, engine not available → error sent to the model
  TF14 repeated calls → values box without duplicates
  TF15 exactly MAX_FUNCTION_ROUNDS rounds of calls, then the answer (boundary)
  TF16 results with errors only: numbers of the text are not verified
  TF17-19 disclaimer (RNF_USA_6) in the outcomes out_of_scope, unverified, unavailable

The test cases of the TCS (TC_7.1.x, derived from the Category Partition of the Test Plan) are in
tests/category_partition/test_assistant_service.py.
"""

import pytest

from app.service.assistant import messages as msg
from app.service.assistant.assistant_service import MAX_FUNCTION_ROUNDS, AssistantService
from app.service.assistant.exceptions import ConsentRequiredError
from app.service.assistant.llm import ChatTurn, FunctionResult, ModelUnavailableError
from app.service.assistant.tools import GET_SITUATION, SIMULATE_EXPENSE
from tests.assistant.fakes import (
    TODAY,
    FakeModel,
    FakeProfiles,
    ScenarioData,
    UnavailableData,
    calls,
    text,
)

QUESTION = "Vorrei comprare un computer da 600 €, riesco a coprire l'affitto a fine mese?"
ANSWER = (
    "L'affitto è coperto, ma l'acquisto intaccherebbe il Safety Buffer di 120,00 €: il Saldo "
    "Minimo scenderebbe a 180,00 € il 30/11/2026. Comprando dopo lo stipendio del 27 "
    "eviteresti il problema."
)


def service(model, data=None, consent=True, timeout=1.0) -> AssistantService:
    return AssistantService(model, data or ScenarioData(), FakeProfiles(consent), timeout)


async def ask(svc: AssistantService, question=QUESTION, context=()):
    return await svc.process_message(7, question, list(context), TODAY)


async def test_tf01_scenario_sc_rf_pre_5():
    model = FakeModel(calls((SIMULATE_EXPENSE, {"amount": 600})), text(ANSWER))
    data = ScenarioData()

    reply = await ask(service(model, data))

    assert reply.outcome == "answer"
    assert reply.text == ANSWER
    assert reply.disclaimer == msg.DISCLAIMER  # RNF_USA_6
    shown = {v.label: v.value for v in reply.values}
    assert shown["Saldo Minimo (con la spesa)"] == "180,00 €"
    assert shown["Livello di rischio (con la spesa)"] == "Attenzione"
    assert data.calls == [("simulate", 7, TODAY, 600, TODAY)]
    # The model received the question, then the function results; today is in the instructions.
    assert model.sent[0] == QUESTION
    assert isinstance(model.sent[1][0], FunctionResult)
    assert "2026-11-20" in model.system_instruction


@pytest.mark.parametrize("consent", [False, None], ids=["TF02-revoked", "TF03-no-profile"])
async def test_without_consent_the_model_is_never_called(consent):
    model = FakeModel()
    with pytest.raises(ConsentRequiredError):
        await ask(service(model, consent=consent))
    assert model.sent == []


async def test_tf04_previous_turns_are_passed_as_context():
    model = FakeModel(text("Di quale importo parliamo?"))
    context = [ChatTurn("user", "Ciao"), ChatTurn("assistant", "Ciao! Come posso aiutarti?")]

    reply = await ask(service(model), "E se aspettassi?", context)

    assert model.history == context
    assert reply.outcome == "answer"  # no numbers: nothing to verify
    assert reply.values == ()


@pytest.mark.parametrize(
    "answer", ["FUORI_AMBITO", "fuori_ambito.", '"FUORI_AMBITO"'], ids=["TF05a", "TF05b", "TF05c"]
)
async def test_out_of_scope_gets_the_standard_message(answer):
    reply = await ask(service(FakeModel(text(answer))), "Chi ha vinto il campionato?")
    assert (reply.outcome, reply.text, reply.values) == ("out_of_scope", msg.OUT_OF_SCOPE, ())


async def test_tf06_values_not_in_the_results_are_replaced_with_the_engine_values():
    model = FakeModel(calls((SIMULATE_EXPENSE, {"amount": 600})), text("Ti restano 420 €."))

    reply = await ask(service(model))

    assert reply.outcome == "unverified"
    assert reply.text == msg.UNVERIFIED
    assert {v.label: v.value for v in reply.values}["Saldo Minimo (con la spesa)"] == "180,00 €"


async def test_tf07_numbers_without_any_function_call_are_replaced_with_the_situation():
    reply = await ask(service(FakeModel(text("Il tuo STS è 480 €."))))

    assert reply.outcome == "unverified"
    assert {v.key for v in reply.values} >= {"safe_to_spend", "risk_level", "minimum_balance"}


async def test_tf08_empty_answer_is_not_shown():
    reply = await ask(service(FakeModel(calls((GET_SITUATION, {})), text(""))))
    assert reply.outcome == "unverified"


@pytest.mark.parametrize(
    "model",
    [
        FakeModel(ModelUnavailableError("503")),
        FakeModel(text("tardi"), delay=0.2),
        FakeModel(*[calls((GET_SITUATION, {}))] * (MAX_FUNCTION_ROUNDS + 1)),
    ],
    ids=["TF09-error", "TF10-deadline", "TF11-endless-calls"],
)
async def test_unavailable_model_shows_current_sts_and_risk(model):
    reply = await ask(service(model, timeout=0.1))

    assert reply.outcome == "unavailable"
    assert reply.text == msg.UNAVAILABLE
    assert {v.key: v.value for v in reply.values} == {
        "safe_to_spend": "480,00 €",
        "risk_level": "Sostenibile",
    }


async def test_tf12_unavailable_model_and_engine_shows_only_the_message():
    reply = await ask(service(FakeModel(ModelUnavailableError("503")), UnavailableData()))
    assert (reply.outcome, reply.text, reply.values) == (
        "unavailable",
        msg.UNAVAILABLE_NO_VALUES,
        (),
    )


async def test_tf13_engine_not_available_yet_the_model_gets_the_error():
    model = FakeModel(calls((GET_SITUATION, {})), text("Il calcolo non è ancora disponibile."))

    reply = await ask(service(model, UnavailableData()), "Quanto posso spendere?")

    assert model.sent[1][0].payload == {"error": msg.TOOL_DATA_UNAVAILABLE}
    assert reply.outcome == "answer"
    assert reply.values == ()


async def test_tf14_values_of_repeated_calls_are_not_duplicated():
    model = FakeModel(
        calls((SIMULATE_EXPENSE, {"amount": 600}), (SIMULATE_EXPENSE, {"amount": 600})),
        text(ANSWER),
    )
    reply = await ask(service(model))
    labels = [v.label for v in reply.values]
    assert len(labels) == len(set(labels))


async def test_tf15_exactly_max_function_rounds_then_the_answer():
    data = ScenarioData()
    model = FakeModel(
        *[calls((GET_SITUATION, {}))] * MAX_FUNCTION_ROUNDS,
        text("Il tuo Safe-to-Spend è 480,00 €."),
    )
    reply = await ask(service(model, data))

    assert reply.outcome == "answer"
    assert len(data.calls) == MAX_FUNCTION_ROUNDS


async def test_tf16_results_with_errors_do_not_verify_the_numbers():
    model = FakeModel(calls((SIMULATE_EXPENSE, {"amount": -600})), text("Ti resterebbero 600 €."))
    reply = await ask(service(model))

    assert "error" in model.sent[1][0].payload
    assert (reply.outcome, reply.text) == ("unverified", msg.UNVERIFIED)


@pytest.mark.parametrize(
    ("model", "outcome"),
    [
        (FakeModel(text(msg.OUT_OF_SCOPE_MARKER)), "out_of_scope"),
        (FakeModel(text("Ti restano 999 €.")), "unverified"),
        (FakeModel(ModelUnavailableError("503")), "unavailable"),
    ],
    ids=["TF17-out-of-scope", "TF18-unverified", "TF19-unavailable"],
)
async def test_disclaimer_in_every_outcome(model, outcome):
    reply = await ask(service(model))

    assert reply.outcome == outcome
    assert reply.disclaimer == msg.DISCLAIMER
