"""Unit testing e Category Partition per AssistantMessageRequest (POST /assistant/messages)
UC_RF_PRE_5 - SS7 (RF_PRE_5, RNF_PV_1, RNF_PR_2)

Categorie
  text            vuoto [error] | solo spazi [error] | 1 carattere | 500 caratteri (massimo)
                  | 501 caratteri [error] | con spazi iniziali e finali
  context         assente (lista vuota) | 10 turni (massimo) | 11 turni [error]
  role del turno  user | assistant | altro valore [error]
  text del turno  vuoto [error] | 2000 caratteri (massimo) | 2001 caratteri [error]

Test frame (un solo valore non valido per frame [error])
  TF01 text vuoto [error]                  TF02 text di soli spazi [error]
  TF03 text di 501 caratteri [error]       TF04 text di 1 carattere, context assente
  TF05 text di 500 caratteri               TF06 text con spazi: rimossi
  TF07 context di 10 turni, ruoli user e assistant, turno di 2000 caratteri
  TF08 context di 11 turni [error]         TF09 ruolo "system" [error]
  TF10 turno vuoto [error]                 TF11 turno di 2001 caratteri [error]

ID provvisori TC_7.5.<TF>: da allineare alla numerazione del TCS.
"""

import pytest
from pydantic import ValidationError

from app.api.dto.assistant.schema import (
    MAX_CONTEXT_TURNS,
    MAX_QUESTION_LENGTH,
    MAX_TURN_LENGTH,
    AssistantMessageRequest,
)


def turns(count, text="Ok"):
    return [{"role": ("user", "assistant")[i % 2], "text": text} for i in range(count)]


class TestAssistantMessageRequest:
    """Test Driver per la validazione di AssistantMessageRequest."""

    @pytest.mark.parametrize(
        "body",
        [
            pytest.param({"text": ""}, id="TC_7.5.1"),
            pytest.param({"text": "   "}, id="TC_7.5.2"),
            pytest.param({"text": "a" * (MAX_QUESTION_LENGTH + 1)}, id="TC_7.5.3"),
            pytest.param({"text": "Ciao", "context": turns(MAX_CONTEXT_TURNS + 1)}, id="TC_7.5.8"),
            pytest.param(
                {"text": "Ciao", "context": [{"role": "system", "text": "Ok"}]}, id="TC_7.5.9"
            ),
            pytest.param({"text": "Ciao", "context": turns(1, " ")}, id="TC_7.5.10"),
            pytest.param(
                {"text": "Ciao", "context": turns(1, "a" * (MAX_TURN_LENGTH + 1))},
                id="TC_7.5.11",
            ),
        ],
    )
    def test_request_not_valid(self, body):
        with pytest.raises(ValidationError):
            AssistantMessageRequest.model_validate(body)

    @pytest.mark.parametrize(
        ("body", "text", "context_length"),
        [
            pytest.param({"text": "?"}, "?", 0, id="TC_7.5.4"),
            pytest.param(
                {"text": "a" * MAX_QUESTION_LENGTH}, "a" * MAX_QUESTION_LENGTH, 0, id="TC_7.5.5"
            ),
            pytest.param(
                {"text": "  Quanto posso spendere?  "}, "Quanto posso spendere?", 0, id="TC_7.5.6"
            ),
            pytest.param(
                {"text": "Ciao", "context": turns(MAX_CONTEXT_TURNS, "a" * MAX_TURN_LENGTH)},
                "Ciao",
                MAX_CONTEXT_TURNS,
                id="TC_7.5.7",
            ),
        ],
    )
    def test_request_valid(self, body, text, context_length):
        request = AssistantMessageRequest.model_validate(body)

        assert request.text == text
        assert len(request.context) == context_length
