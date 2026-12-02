"""User-facing messages and route metadata of SS5, Gestione Obiettivi (RF_OBI_1, RF_OBI_2)."""

GOAL_TAG = "Goals"
GOAL_PREFIX = "/goals"

GOAL_NOT_FOUND = "Obiettivo non trovato"
NAME_BLANK = "Il nome dell'obiettivo non può essere vuoto"
DEADLINE_NOT_FUTURE = "La scadenza dell'obiettivo deve essere successiva a oggi"
INSTALLMENT_ABOVE_TARGET = "L'accantonamento non può superare l'importo da raggiungere"
NEW_DEADLINE_NOT_LATER = "La nuova scadenza deve essere successiva alla scadenza attuale"
NO_SAVING_CATEGORY = "Nessuna categoria di uscita disponibile per l'accantonamento"
RISKY_ACCRUAL = (
    "Con questo accantonamento il livello di rischio diventa {level}: "
    "il saldo previsto scende sotto il Safety Buffer. Conferma per salvare comunque."
)
ACCRUAL_NAME = "Accantonamento: {name}"

GOAL_CREATED = "Obiettivo creato"
GOAL_UPDATED = "Obiettivo aggiornato"
GOAL_EXTENDED = "Scadenza prorogata"
GOAL_CONTRIBUTION_RECORDED = "Versamento registrato"
GOAL_DELETED = "Obiettivo eliminato"
