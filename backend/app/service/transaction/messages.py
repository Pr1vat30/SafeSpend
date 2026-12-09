"""User-facing messages and route metadata of the transaction module (SS3), in Italian
(RNF_IN_2)."""

from datetime import date
from decimal import Decimal

RECONCILIATION_TAG = "Reconciliations"
RECONCILIATION_PREFIX = "/reconciliations"
CATEGORY_TAG = "Categories"
CATEGORY_PREFIX = "/categories"
TRANSACTION_TAG = "Transactions"
TRANSACTION_PREFIX = "/transactions"
OCR_PREFIX = "/transactions/ocr"


CATEGORY_NOT_FOUND = "Categoria non trovata"
CATEGORY_TYPE_MISMATCH = "La categoria scelta non è valida per questo tipo di transazione"
CATEGORY_DUPLICATE = "Esiste già una categoria con questo nome"
CATEGORY_DEFAULT_PROTECTED = "Le categorie predefinite non possono essere modificate o eliminate"
CATEGORY_FALLBACK_MISSING = "La categoria predefinita «Altro» non è disponibile"
CATEGORY_CREATED = "Categoria creata"
CATEGORY_RENAMED = "Categoria rinominata"
CATEGORY_DELETED = "Categoria eliminata"

TRANSACTION_NOT_FOUND = "Transazione non trovata"
TRANSACTION_NOT_EDITABLE = "Le rettifiche di saldo non possono essere modificate o eliminate qui"
TRANSACTION_CREATED = "Transazione registrata"
TRANSACTION_UPDATED = "Transazione aggiornata"
TRANSACTION_DELETED = "Transazione eliminata"
INVALID_PERIOD = "La data di inizio non può essere successiva alla data di fine"

RECONCILIATION_NOT_FOUND = "Riconciliazione non trovata"
RECONCILIATION_CREATED = "Saldo riconciliato"
RECONCILIATION_NO_ADJUSTMENT = "Saldo già allineato: nessuna rettifica necessaria"
FUTURE_RECONCILIATION_DATE = "La data di riconciliazione non può essere futura"

OCR_UNSUPPORTED_FILE = (
    "Formato non supportato: carica un'immagine JPG o PNG o un PDF di una pagina, massimo 10 MB"
)
OCR_UNREADABLE = (
    "Impossibile leggere l'immagine. Riprova con una foto più nitida o inserisci la transazione"
    " manualmente"
)


def reconciliation_description(calculated: Decimal, real: Decimal) -> str:
    """Default description for an automatic balance reconciliation adjustment (max 140 chars)."""
    return f"Rettifica saldo (da {_euro(calculated)} a {_euro(real)})"[:140]


def _euro(amount: Decimal) -> str:
    """RNF_IN_4: Italian format with thousands dot and decimal comma, e.g. -1.234,56 €."""
    text = f"{amount:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{text} €"


def transaction_before_reconciliation(base_message: str, reconciliation_date: date) -> str:
    """RF_SAL_1: warn that movements on or before the last reconciliation do not alter B0."""
    return (
        f"{base_message}. La data è uguale o anteriore all'ultima riconciliazione "
        f"({reconciliation_date:%d/%m/%Y}), quindi il saldo di partenza non cambia: "
        "esegui una nuova riconciliazione se desideri aggiornare il saldo."
    )


def category_in_use(name: str, rules: int, planned: int) -> str:
    """Why a category cannot be deleted: other modules still use it."""
    parts = []
    if rules:
        label = "regola ricorrente" if rules == 1 else "regole ricorrenti"
        parts.append(f"{rules} {label}")
    if planned:
        label = "transazione pianificata" if planned == 1 else "transazioni pianificate"
        parts.append(f"{planned} {label}")
    used_by = " e da ".join(parts)
    return (
        f"La categoria «{name}» non può essere eliminata perché è usata da {used_by}. "
        "Cambia la categoria di questi elementi o rimuovili, poi riprova."
    )
