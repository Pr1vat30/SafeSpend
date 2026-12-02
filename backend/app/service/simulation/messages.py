"""User-facing messages of SS6 (What-if simulation and Alternative Simulator), in Italian
(RNF_IN_2)."""

SIMULATION_TAG = "Simulation"
SIMULATION_PREFIX = "/simulation"

# UC_RF_PRE_2, error flows 4.a and 4.b (texts from the RAD)
AMOUNT_NOT_POSITIVE = "Inserire un importo maggiore di zero"
AMOUNT_TWO_DECIMALS = "L'importo può avere al massimo due decimali"
DATE_OUT_OF_HORIZON = "La data deve essere compresa tra oggi e la fine dell'orizzonte"
CATEGORY_NOT_FOUND = "Categoria non trovata"
SETUP_REQUIRED = "Inserisci il saldo iniziale per simulare una spesa"

SIMULATION_DONE = "Simulazione completata: nessun dato è stato salvato"

# RNF_USA_6: shown on the simulation page
DISCLAIMER = "Informazioni a supporto delle tue decisioni, non consulenza finanziaria"

# UC_RF_PRE_3 (Alternative Simulator), error flows 4.a and 10.a
POSTPONED_DATE_INVALID = (
    "La data di posticipo deve essere successiva alla data della spesa ed entro 24 mesi"
)
POSTPONE_CHOICE_DOUBLE = "Indica una data di posticipo oppure la prossima entrata, non entrambe"
NO_NEXT_INCOME = "Non ci sono entrate ricorrenti a cui posticipare la spesa"
INSTALLMENTS_OUT_OF_RANGE = "Il numero di rate deve essere compreso tra 2 e 24"
TAEG_INVALID = "Il TAEG non può essere negativo"
INSTALLMENT_PARAMS_INCOMPLETE = "Per il pagamento a rate indica numero di rate e TAEG"
MODE_NOT_REQUESTED = "Indica i parametri della modalità scelta"
ALTERNATIVES_DONE = "Confronto completato: nessun dato è stato salvato"
OPTION_APPLIED = "Modalità applicata: STS e proiezione sono stati ricalcolati"
APPLIED_DESCRIPTION = "Scelta dall'Alternative Simulator"
INSTALLMENT_NAME = "{name} ({n} rate)"
