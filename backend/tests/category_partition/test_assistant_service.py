"""Unit testing e Category Partition per AssistantService.process_message
UC_RF_PRE_5 - SS7 (RF_PRE_5, RNF_AF_4, RNF_AF_7, RNF_USA_6)

Specifica Category Partition completa nel docstring di tests/assistant/test_assistant_service.py
(TF01-TF14, test in main). Il modello è sostituito dallo stub FakeModel. Frame aggiunti:

Categorie aggiunte
  giri di Function Calling   esattamente MAX_FUNCTION_ROUNDS (4) [property Calls]
  esito delle funzioni       tutte con errore [if Calls]
  disclaimer (RNF_USA_6)     negli esiti out_of_scope, unverified, unavailable
                             (nell'esito answer è verificato da TF01)

Test frame
  TF15 quattro giri di chiamate, poi testo con valori dei risultati: risposta mostrata
  TF16 chiamata con argomenti non validi, poi testo con numeri: i risultati con errore non
       contano, risposta sostituita con la situazione attuale
  TF17-19 nota "non consulenza finanziaria" negli esiti out_of_scope, unverified, unavailable

ID provvisori TC_7.1.<TF>: da allineare alla numerazione del TCS.
"""

import pytest

from app.service.assistant import messages as msg
from app.service.assistant.assistant_service import MAX_FUNCTION_ROUNDS, AssistantService
from app.service.assistant.llm import ModelUnavailableError
from app.service.assistant.tools import GET_SITUATION, SIMULATE_EXPENSE
from tests.assistant.fakes import TODAY, FakeModel, FakeProfiles, ScenarioData, calls, text

QUESTION = "Posso comprare un computer da 600 €?"
# Testo della nota come scritto in RNF_USA_6 del RAD (oracolo indipendente dal codice).
RAD_DISCLAIMER = "Informazioni a supporto delle tue decisioni, non consulenza finanziaria"


def service(model, data=None) -> AssistantService:
    return AssistantService(model, data or ScenarioData(), FakeProfiles(True), 1.0)


async def ask(model, data=None):
    return await service(model, data).process_message(7, QUESTION, [], TODAY)


class TestAssistantService:
    """Test Driver per AssistantService.process_message."""

    @pytest.mark.parametrize("tc", [pytest.param(None, id="TC_7.1.15")])
    async def test_process_message_exactly_max_rounds(self, tc):
        data = ScenarioData()
        model = FakeModel(
            *[calls((GET_SITUATION, {}))] * MAX_FUNCTION_ROUNDS,
            text("Il tuo Safe-to-Spend è 480,00 €."),
        )

        reply = await ask(model, data)

        assert reply.outcome == "answer"
        assert reply.text == "Il tuo Safe-to-Spend è 480,00 €."
        assert len(data.calls) == MAX_FUNCTION_ROUNDS

    @pytest.mark.parametrize("tc", [pytest.param(None, id="TC_7.1.16")])
    async def test_process_message_results_with_error_do_not_verify_values(self, tc):
        model = FakeModel(
            calls((SIMULATE_EXPENSE, {"amount": -600})),
            text("Ti resterebbero 600 €."),
        )

        reply = await ask(model)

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
        reply = await ask(model)

        assert reply.outcome == outcome
        assert reply.disclaimer == RAD_DISCLAIMER
