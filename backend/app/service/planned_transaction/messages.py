"""User-facing messages of the module: Planned transactions (RF_CF_6), in Italian (RNF_IN_2)."""

PLANNED_TAG = "Planned transactions"
PLANNED_PREFIX = "/planned-transactions"

PLANNED_NOT_FOUND = "Movimento pianificato non trovato"
CATEGORY_NOT_FOUND = "Categoria non trovata"
CATEGORY_INCOMPATIBLE = "La categoria non è compatibile con il tipo del movimento"
DATE_IN_PAST = "La data del movimento pianificato non può essere nel passato"
DATE_TOO_FAR = "La data del movimento pianificato deve essere entro 24 mesi da oggi"
ONLY_PLANNED_EDITABLE = "Si può modificare solo un movimento ancora pianificato"
ONLY_PENDING_INCOME = (
    "Solo gli incassi in attesa di conferma possono essere confermati, rifiutati o rinviati"
)
ONLY_PLANNED_CANCELLABLE = (
    "Si può annullare solo un movimento ancora pianificato: "
    "per un incasso in attesa usa la conferma o il rifiuto"
)
RECORDED_NOT_DELETABLE = (
    "Il movimento è già stato registrato come transazione e non può essere eliminato"
)
