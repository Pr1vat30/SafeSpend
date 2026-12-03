"""OpenAPI documentation of the SafeSpend API (Swagger UI at /docs, ReDoc at /redoc).

Adds the general description and the description of every tag, and documents the real error
format: every error is an `APIResponse` with `success = false` and the message in `error`
(see `app/core/exceptions.py`), not FastAPI's default `{"detail": ...}`.
"""

from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

DESCRIPTION = """
API REST di **SafeSpend**, lo strumento che stima quanto si può spendere oggi (**Safe-to-Spend**,
STS) senza mettere a rischio le spese già previste.

## Autenticazione
1. `POST /api/v1/auth/register` crea l'account, `POST /api/v1/auth/login` restituisce un token JWT
   valido **60 minuti**.
2. Le altre API richiedono l'intestazione `Authorization: Bearer <token>`: in questa pagina usa il
   pulsante **Authorize**.
3. `POST /api/v1/auth/logout` revoca il token. Ogni API legge e modifica solo i dati dell'utente
   autenticato: la risorsa di un altro utente risponde **404** (RNF_SE_3).

## Formato delle risposte
Tutte le risposte usano lo stesso involucro:

```json
{ "success": true, "message": "Success", "error": null, "data": { } }
```

In caso di errore `success` è `false`, `message` è `null` e `error` contiene il messaggio in
italiano da mostrare all'utente. Per gli errori di validazione (422) `data` contiene l'elenco dei
campi non validi.

| Codice | Significato |
|---|---|
| 400 | Regola di business violata (es. data nel passato, categoria incompatibile) |
| 401 | Token mancante, non valido, scaduto o revocato; credenziali errate |
| 403 | Operazione non consentita (es. modifica di una categoria predefinita) |
| 404 | Risorsa inesistente o di un altro utente |
| 409 | Conflitto con lo stato attuale (es. email già registrata, voce non più modificabile) |
| 422 | Dati della richiesta non validi |
| 423 | Account bloccato per 15 minuti dopo 5 accessi falliti |
| 500 | Errore imprevisto |

## Formati
- Importi: stringhe decimali con al massimo due decimali (es. `"1234.56"`), mai numeri in virgola
  mobile (RNF_IM_2).
- Date: formato ISO `AAAA-MM-GG`; il "giorno di oggi" è calcolato nel fuso Europe/Rome.
- Le simulazioni (`/simulation/what-if`, `/simulation/alternatives`) non salvano alcun dato
  (RNF_AF_1); solo `/simulation/alternatives/apply` registra la modalità scelta.
- L'OCR (`/transactions/ocr`) restituisce i dati letti senza salvarli: la transazione si crea
  dopo la conferma dell'utente.
"""

# Tags in the order of the subsystems of the SDD
TAGS: list[dict[str, str]] = [
    {"name": "Authentication", "description": "SS1 – Registrazione, accesso, uscita (RF_AUT_1–3)."},
    {
        "name": "Profile",
        "description": "SS1 – Profilo finanziario, configurazione iniziale, Safety Buffer, "
        "consenso AI, esportazione CSV e cancellazione dell'account (RF_AUT_4–5, RF_CF_3).",
    },
    {
        "name": "Transactions",
        "description": "SS3 – Transazioni: registrazione, elenco filtrabile, modifica e "
        "cancellazione (RF_TRA_1–4), precompilazione da scontrino o fattura (OCR, RF_TRA_5).",
    },
    {
        "name": "Categories",
        "description": "SS3 – Categorie predefinite e personali (RF_TRA_6).",
    },
    {
        "name": "Reconciliations",
        "description": "SS3 – Riconciliazione del saldo con eventuale rettifica (RF_SAL_1–2).",
    },
    {"name": "Recurring rules", "description": "SS3 – Voci ricorrenti (RF_CF_2)."},
    {
        "name": "Planned transactions",
        "description": "SS3 – Entrate e uscite pianificate e conferma degli incassi (RF_CF_6).",
    },
    {
        "name": "Dashboard",
        "description": "SS9 – Saldo riconciliato, STS, rischio, proiezione, prossime uscite e "
        "alert (RF_CG_2).",
    },
    {"name": "Calendar", "description": "SS9 – Calendario di entrate e uscite (RF_CG_1)."},
    {
        "name": "Alerts",
        "description": "SS9 – Alert di rischio, scadenze e calo dello STS (RF_CG_3).",
    },
    {
        "name": "Simulation",
        "description": "SS6 – Simulazione di una spesa ipotetica (What-if, RF_PRE_2, RF_PRE_4) e "
        "confronto tra modalità di pagamento immediata, posticipata e a rate (Alternative "
        "Simulator, RF_PRE_3).",
    },
    {
        "name": "Assistant",
        "description": "SS7 – Assistente conversazionale con Function Calling su Google Gemini "
        "API: i valori vengono solo dai motori del backend (RF_PRE_5).",
    },
    {
        "name": "Goals",
        "description": "SS5 – Obiettivi di risparmio e accantonamenti (RF_OBI_1–2).",
    },
    {"name": "Achievements", "description": "SS4 – Achievement a regole fisse (RF_PRE_6)."},
    {"name": "Health", "description": "Stato del servizio e del database."},
]

ERROR_SCHEMA_NAME = "ErrorResponse"
ERROR_SCHEMA: dict[str, Any] = {
    "title": ERROR_SCHEMA_NAME,
    "type": "object",
    "description": "Risposta di errore: stesso involucro delle risposte di successo.",
    "properties": {
        "success": {"type": "boolean", "example": False},
        "message": {"type": "string", "nullable": True, "example": None},
        "error": {"type": "string", "example": "Messaggio di errore in italiano"},
        "data": {
            "nullable": True,
            "description": "Solo per 422: elenco dei campi non validi.",
            "example": None,
        },
    },
    "required": ["success", "error"],
}

STANDARD_ERRORS: dict[str, str] = {
    "401": "Token mancante, non valido, scaduto o revocato",
    "404": "Risorsa inesistente o appartenente a un altro utente",
    "422": "Dati della richiesta non validi: `data` elenca i campi errati",
}


def _error_response(description: str) -> dict[str, Any]:
    return {
        "description": description,
        "content": {
            "application/json": {"schema": {"$ref": f"#/components/schemas/{ERROR_SCHEMA_NAME}"}}
        },
    }


def error_responses(errors: dict[int, str]) -> dict[int | str, dict[str, Any]]:
    """Route-level documentation of specific errors, e.g.
    `@router.post(..., responses=error_responses({409: "Email già registrata"}))`."""
    return {code: _error_response(text) for code, text in errors.items()}


def document_errors(schema: dict[str, Any]) -> dict[str, Any]:
    """Uses ErrorResponse for every error and adds 401 (protected routes) and 404 (routes with
    an identifier in the path)."""
    for path, operations in schema.get("paths", {}).items():
        for operation in operations.values():
            responses = operation.setdefault("responses", {})
            if "422" in responses:
                responses["422"] = _error_response(STANDARD_ERRORS["422"])
            if operation.get("security"):
                responses.setdefault("401", _error_response(STANDARD_ERRORS["401"]))
            if "{" in path:
                responses.setdefault("404", _error_response(STANDARD_ERRORS["404"]))
            for code in ("200", "201"):
                if responses.get(code, {}).get("description") == "Successful Response":
                    responses[code]["description"] = "Operazione riuscita"
            if responses.get("204", {}).get("description") == "Successful Response":
                responses["204"]["description"] = "Operazione riuscita, nessun contenuto"
    components = schema.setdefault("components", {}).setdefault("schemas", {})
    components[ERROR_SCHEMA_NAME] = ERROR_SCHEMA
    for unused in ("HTTPValidationError", "ValidationError"):
        components.pop(unused, None)
    return schema


def build_openapi(app: FastAPI) -> dict[str, Any]:
    """Schema served at /openapi.json, generated once and cached."""
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(
        title=app.title,
        version=app.version,
        description=DESCRIPTION,
        routes=app.routes,
        tags=TAGS,
    )
    app.openapi_schema = document_errors(schema)
    return app.openapi_schema
