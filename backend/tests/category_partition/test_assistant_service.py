"""Unit testing e Category Partition per AssistantService.process_message
UC_RF_PRE_5 - SS7 (RF_PRE_5, RNF_AF_4, RNF_AF_7, RNF_PV_2, RNF_USA_6)

Il modello di linguaggio è sostituito dallo stub FakeModel, i dati finanziari da ScenarioData
(valori di SC_RF_PRE_5) o UnavailableData. TF01-TF14 riprendono i test di
tests/assistant/test_assistant_service.py (in main); TF15-TF19 sono i frame aggiunti.

Categorie
  context                  vuoto | turni precedenti
  consenso (ambiente)      dato [property Consent] | revocato [error] | nessun profilo [error]
  risposta del modello     chiamate di funzione e poi testo [if Consent] [property Calls]
                           | testo senza numeri | testo con numeri senza chiamate [if Consent]
                           | testo vuoto [single] | marcatore fuori ambito [single]
                           | errore | oltre il tempo massimo | chiamate senza fine [property Down]
  giri di Function Calling esattamente MAX_FUNCTION_ROUNDS (4) [if Calls]
  controllo dei valori     nei risultati | non nei risultati | risultati solo con errore [if Calls]
  motore                   disponibile | non disponibile [if Down] | non disponibile [if Calls]
  disclaimer (RNF_USA_6)   in ogni esito

Test frame
  TF01 consenso, chiamate, valori nei risultati, motore disponibile (SC_RF_PRE_5)
  TF02 consenso revocato [error]            TF03 nessun profilo [error]
  TF04 turni precedenti, testo senza numeri (UC_RF_PRE_5 3.a)
  TF05 fuori ambito [single]
  TF06 valori non nei risultati: testo standard con i valori del motore
  TF07 numeri senza chiamate: testo standard con la situazione attuale
  TF08 testo vuoto [single]
  TF09 modello in errore    TF10 oltre il tempo massimo    TF11 chiamate senza fine
       (TF09-TF11: STS e livello di rischio attuali)
  TF12 modello e motore non disponibili: solo il messaggio
  TF13 chiamate, motore non disponibile: errore inviato al modello
  TF14 chiamate ripetute: valori senza duplicati
  TF15 quattro giri di chiamate, poi testo con valori dei risultati: risposta mostrata
  TF16 chiamata con argomenti non validi, poi testo con numeri: i risultati con errore non
       contano, risposta sostituita con la situazione attuale
  TF17-19 nota "non consulenza finanziaria" negli esiti out_of_scope, unverified, unavailable

ID provvisori TC_7.1.<TF>: da allineare alla numerazione del TCS.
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
# Testo della nota come scritto in RNF_USA_6 del RAD (oracolo indipendente dal codice).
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

        assert reply.outcome == "answer"
        assert reply.text == ANSWER
        assert reply.disclaimer == RAD_DISCLAIMER
        shown = {v.label: v.value for v in reply.values}
        assert shown["Saldo Minimo (con la spesa)"] == "180,00 €"
        assert shown["Livello di rischio (con la spesa)"] == "Attenzione"
        assert data.calls == [("simulate", 7, TODAY, 600, TODAY)]
        assert model.sent[0] == QUESTION
        assert isinstance(model.sent[1][0], FunctionResult)
        assert "2026-11-20" in model.system_instruction

    @pytest.mark.parametrize(
        "consent", [pytest.param(False, id="TC_7.1.2"), pytest.param(None, id="TC_7.1.3")]
    )
    async def test_process_message_without_consent(self, consent):
        model = FakeModel()

        with pytest.raises(ConsentRequiredError):
            await ask(service(model, consent=consent))
        assert model.sent == []

    @tc("TC_7.1.4")
    async def test_process_message_previous_turns_as_context(self, tc):
        model = FakeModel(text("Di quale importo parliamo?"))
        context = [ChatTurn("user", "Ciao"), ChatTurn("assistant", "Ciao! Come posso aiutarti?")]

        reply = await ask(service(model), "E se aspettassi?", context)

        assert model.history == context
        assert reply.outcome == "answer"
        assert reply.values == ()

    @tc("TC_7.1.5")
    async def test_process_message_out_of_scope(self, tc):
        for answer in ("FUORI_AMBITO", "fuori_ambito.", '"FUORI_AMBITO"'):
            reply = await ask(service(FakeModel(text(answer))), "Chi ha vinto il campionato?")

            assert (reply.outcome, reply.text, reply.values) == (
                "out_of_scope",
                msg.OUT_OF_SCOPE,
                (),
            )

    @tc("TC_7.1.6")
    async def test_process_message_values_not_in_the_results(self, tc):
        model = FakeModel(calls((SIMULATE_EXPENSE, {"amount": 600})), text("Ti restano 420 €."))

        reply = await ask(service(model))

        assert reply.outcome == "unverified"
        assert reply.text == msg.UNVERIFIED
        assert {v.label: v.value for v in reply.values}["Saldo Minimo (con la spesa)"] == (
            "180,00 €"
        )

    @tc("TC_7.1.7")
    async def test_process_message_numbers_without_function_calls(self, tc):
        reply = await ask(service(FakeModel(text("Il tuo STS è 480 €."))))

        assert reply.outcome == "unverified"
        assert {v.key for v in reply.values} >= {"safe_to_spend", "risk_level", "minimum_balance"}

    @tc("TC_7.1.8")
    async def test_process_message_empty_answer(self, tc):
        reply = await ask(service(FakeModel(calls((GET_SITUATION, {})), text(""))))

        assert reply.outcome == "unverified"

    @pytest.mark.parametrize(
        "model",
        [
            pytest.param(FakeModel(ModelUnavailableError("503")), id="TC_7.1.9"),
            pytest.param(FakeModel(text("tardi"), delay=0.2), id="TC_7.1.10"),
            pytest.param(
                FakeModel(*[calls((GET_SITUATION, {}))] * (MAX_FUNCTION_ROUNDS + 1)),
                id="TC_7.1.11",
            ),
        ],
    )
    async def test_process_message_model_unavailable(self, model):
        reply = await ask(service(model, timeout=0.1))

        assert reply.outcome == "unavailable"
        assert reply.text == msg.UNAVAILABLE
        assert {v.key: v.value for v in reply.values} == CURRENT_STS_AND_RISK

    @tc("TC_7.1.12")
    async def test_process_message_model_and_engine_unavailable(self, tc):
        reply = await ask(service(FakeModel(ModelUnavailableError("503")), UnavailableData()))

        assert (reply.outcome, reply.text, reply.values) == (
            "unavailable",
            msg.UNAVAILABLE_NO_VALUES,
            (),
        )

    @tc("TC_7.1.13")
    async def test_process_message_engine_unavailable_error_to_the_model(self, tc):
        model = FakeModel(calls((GET_SITUATION, {})), text("Il calcolo non è ancora disponibile."))

        reply = await ask(service(model, UnavailableData()), "Quanto posso spendere?")

        assert model.sent[1][0].payload == {"error": msg.TOOL_DATA_UNAVAILABLE}
        assert reply.outcome == "answer"
        assert reply.values == ()

    @tc("TC_7.1.14")
    async def test_process_message_repeated_calls_without_duplicates(self, tc):
        model = FakeModel(
            calls((SIMULATE_EXPENSE, {"amount": 600}), (SIMULATE_EXPENSE, {"amount": 600})),
            text(ANSWER),
        )

        reply = await ask(service(model))

        labels = [v.label for v in reply.values]
        assert len(labels) == len(set(labels))

    @tc("TC_7.1.15")
    async def test_process_message_exactly_max_rounds(self, tc):
        data = ScenarioData()
        model = FakeModel(
            *[calls((GET_SITUATION, {}))] * MAX_FUNCTION_ROUNDS,
            text("Il tuo Safe-to-Spend è 480,00 €."),
        )

        reply = await ask(service(model, data), "Posso comprare un computer da 600 €?")

        assert reply.outcome == "answer"
        assert reply.text == "Il tuo Safe-to-Spend è 480,00 €."
        assert len(data.calls) == MAX_FUNCTION_ROUNDS

    @tc("TC_7.1.16")
    async def test_process_message_results_with_error_do_not_verify_values(self, tc):
        model = FakeModel(
            calls((SIMULATE_EXPENSE, {"amount": -600})),
            text("Ti resterebbero 600 €."),
        )

        reply = await ask(service(model), "Posso comprare un computer da 600 €?")

        assert reply.outcome == "unverified"
        assert reply.text == msg.UNVERIFIED
        assert {v.key for v in reply.values} >= {"safe_to_spend", "risk_level"}
        assert "error" in model.sent[1][0].payload

    @pytest.mark.parametrize(
        ("model", "outcome"),
        [
            pytest.param(FakeModel(text(msg.OUT_OF_SCOPE_MARKER)), "out_of_scope", id="TC_7.1.17"),
            pytest.param(FakeModel(text("Ti restano 999 €.")), "unverified", id="TC_7.1.18"),
            pytest.param(FakeModel(ModelUnavailableError("503")), "unavailable", id="TC_7.1.19"),
        ],
    )
    async def test_process_message_disclaimer_in_every_outcome(self, model, outcome):
        reply = await ask(service(model), "Posso comprare un computer da 600 €?")

        assert reply.outcome == outcome
        assert reply.disclaimer == RAD_DISCLAIMER
