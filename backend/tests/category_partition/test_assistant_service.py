"""Unit testing e Category Partition di AssistantService.process_message (TCS, SS7, TC_7.1.x)
UC_RF_PRE_5 - SS7 (RF_PRE_5, RNF_AF_4, RNF_AF_7, RNF_PV_2, RNF_USA_6)

Ogni caso è identificato dal Test Case ID della Test Case Specification; categorie, scelte,
vincoli e test frame sono nel Test Plan (Unit Test Cases → SS7 → AssistantService). Il modello
di linguaggio è sostituito dallo stub FakeModel, i dati finanziari da ScenarioData (valori di
SC_RF_PRE_5) o UnavailableData. Altri test dell'assistente: tests/assistant/.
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
# Nota di RNF_USA_6, come scritta nel RAD (oracolo indipendente dal codice).
RAD_DISCLAIMER = "Informazioni a supporto delle tue decisioni, non consulenza finanziaria"
CURRENT_STS_AND_RISK = {"safe_to_spend": "480,00 €", "risk_level": "Sostenibile"}


def service(model, data=None, consent=True, timeout=1.0) -> AssistantService:
    return AssistantService(model, data or ScenarioData(), FakeProfiles(consent), timeout)


async def ask(svc: AssistantService, question=QUESTION, context=()):
    return await svc.process_message(7, question, list(context), TODAY)


def tc(code: str):
    return pytest.mark.parametrize("tc", [pytest.param(None, id=code)])


class TestAssistantService:
    """Test Driver per AssistantService.process_message."""

    @tc("TC_7.1.1")
    async def test_process_message_scenario_sc_rf_pre_5(self, tc):
        model = FakeModel(calls((SIMULATE_EXPENSE, {"amount": 600})), text(ANSWER))
        data = ScenarioData()

        reply = await ask(service(model, data))

        assert (reply.outcome, reply.text, reply.disclaimer) == ("answer", ANSWER, RAD_DISCLAIMER)
        shown = {v.label: v.value for v in reply.values}
        assert shown["Saldo Minimo (con la spesa)"] == "180,00 €"
        assert shown["Livello di rischio (con la spesa)"] == "Attenzione"
        assert data.calls == [("simulate", 7, TODAY, 600, TODAY)]
        assert model.sent[0] == QUESTION
        assert isinstance(model.sent[1][0], FunctionResult)

    @tc("TC_7.1.2")
    async def test_process_message_consent_revoked(self, tc):
        model = FakeModel()

        with pytest.raises(ConsentRequiredError):
            await ask(service(model, consent=False))
        assert model.sent == []

    @tc("TC_7.1.3")
    async def test_process_message_previous_turns(self, tc):
        model = FakeModel(text("Di quale importo parliamo?"))
        context = [ChatTurn("user", "Ciao"), ChatTurn("assistant", "Ciao! Come posso aiutarti?")]

        reply = await ask(service(model), "E se aspettassi?", context)

        assert model.history == context
        assert (reply.outcome, reply.values, reply.disclaimer) == ("answer", (), RAD_DISCLAIMER)

    @tc("TC_7.1.4")
    async def test_process_message_out_of_scope(self, tc):
        model = FakeModel(text(msg.OUT_OF_SCOPE_MARKER))

        reply = await ask(service(model), "Chi ha vinto il campionato?")

        assert (reply.outcome, reply.text, reply.values) == ("out_of_scope", msg.OUT_OF_SCOPE, ())
        assert reply.disclaimer == RAD_DISCLAIMER

    @tc("TC_7.1.5")
    async def test_process_message_value_not_in_the_results(self, tc):
        model = FakeModel(calls((SIMULATE_EXPENSE, {"amount": 600})), text("Ti restano 420 €."))

        reply = await ask(service(model))

        assert (reply.outcome, reply.text) == ("unverified", msg.UNVERIFIED)
        shown = {v.label: v.value for v in reply.values}
        assert shown["Saldo Minimo (con la spesa)"] == "180,00 €"
        assert reply.disclaimer == RAD_DISCLAIMER

    @tc("TC_7.1.6")
    async def test_process_message_numbers_without_function_calls(self, tc):
        reply = await ask(service(FakeModel(text("Il tuo STS è 480 €."))))

        assert (reply.outcome, reply.text) == ("unverified", msg.UNVERIFIED)
        assert {v.key for v in reply.values} >= {"safe_to_spend", "risk_level", "minimum_balance"}
        assert reply.disclaimer == RAD_DISCLAIMER

    @tc("TC_7.1.7")
    async def test_process_message_model_error(self, tc):
        reply = await ask(service(FakeModel(ModelUnavailableError("503"))))

        assert (reply.outcome, reply.text) == ("unavailable", msg.UNAVAILABLE)
        assert {v.key: v.value for v in reply.values} == CURRENT_STS_AND_RISK
        assert reply.disclaimer == RAD_DISCLAIMER

    @tc("TC_7.1.8")
    async def test_process_message_model_error_and_engine_unavailable(self, tc):
        model = FakeModel(ModelUnavailableError("503"))

        reply = await ask(service(model, UnavailableData()))

        assert (reply.outcome, reply.text, reply.values) == (
            "unavailable",
            msg.UNAVAILABLE_NO_VALUES,
            (),
        )

    @tc("TC_7.1.9")
    async def test_process_message_engine_unavailable_during_the_calls(self, tc):
        model = FakeModel(calls((GET_SITUATION, {})), text("Il calcolo non è ancora disponibile."))

        reply = await ask(service(model, UnavailableData()), "Quanto posso spendere?")

        assert model.sent[1][0].payload == {"error": msg.TOOL_DATA_UNAVAILABLE}
        assert (reply.outcome, reply.values) == ("answer", ())

    @tc("TC_7.1.10")
    async def test_process_message_model_slower_than_the_deadline(self, tc):
        model = FakeModel(text("Risposta in ritardo"), delay=0.2)

        reply = await ask(service(model, timeout=0.1))  # in esercizio 10 s (RNF_AF_4)

        assert (reply.outcome, reply.text) == ("unavailable", msg.UNAVAILABLE)
        assert {v.key: v.value for v in reply.values} == CURRENT_STS_AND_RISK

    @tc("TC_7.1.11")
    async def test_process_message_too_many_function_rounds(self, tc):
        model = FakeModel(*[calls((GET_SITUATION, {}))] * (MAX_FUNCTION_ROUNDS + 1))

        reply = await ask(service(model))

        assert (reply.outcome, reply.text) == ("unavailable", msg.UNAVAILABLE)
        assert {v.key: v.value for v in reply.values} == CURRENT_STS_AND_RISK
