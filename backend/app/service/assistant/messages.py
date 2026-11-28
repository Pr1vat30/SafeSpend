"""User-facing texts of SS7 (AI assistant), in Italian (RNF_IN_2), and the model instructions."""

# Routes
ASSISTANT_TAG = "Assistente"
ASSISTANT_PREFIX = "/assistant"

# Consent (RNF_PV_2)
CONSENT_REQUIRED = "Per usare l'assistente devi prima attivare il consenso nel profilo finanziario"

# Standard replies (RF_PRE_5, RNF_AF_4, RNF_AF_7)
DISCLAIMER = "Informazioni a supporto delle tue decisioni, non consulenza finanziaria"  # RNF_USA_6
OUT_OF_SCOPE = (
    "Posso rispondere solo a domande sulla tua situazione finanziaria: saldo, Safe-to-Spend, "
    "scadenze e sostenibilità di una spesa."
)
UNAVAILABLE = "Assistente non disponibile. Ecco i valori aggiornati calcolati da SafeSpend."
UNAVAILABLE_NO_VALUES = "Assistente non disponibile. Riprova tra qualche minuto."
UNVERIFIED = (
    "Non riesco a darti una spiegazione affidabile per questa domanda. "
    "Ecco i valori calcolati da SafeSpend."
)
UNVERIFIED_NO_VALUES = (
    "Non riesco a darti una spiegazione affidabile per questa domanda: prova a riformularla."
)

# Errors returned to the model as function results (no numbers: they would be checked)
TOOL_UNKNOWN = "Funzione non disponibile"
TOOL_DATA_UNAVAILABLE = "Dati non ancora disponibili: rispondi che il calcolo non è disponibile"
AMOUNT_INVALID = "L'importo deve essere un numero maggiore di zero con al massimo due decimali"
DATE_INVALID = "La data deve essere nel formato AAAA-MM-GG"
INSTALLMENTS_INVALID = "Il numero di rate deve essere tra 2 e 24"
INSTALLMENTS_NEED_TAEG = "Per il pagamento a rate servono sia il numero di rate sia il TAEG"
TAEG_INVALID = "Il TAEG deve essere una percentuale tra 0 e 100"

# Labels of the values box (RF_PRE_5: values shown apart from the generated text)
LABELS = {
    "balance_today": "Saldo previsto a fine giornata",
    "minimum_balance": "Saldo Minimo",
    "critical_date": "Data Critica",
    "safe_to_spend": "Safe-to-Spend",
    "daily_safe_to_spend": "Safe-to-Spend giornaliero",
    "risk_level": "Livello di rischio",
    "safety_buffer": "Safety Buffer",
    "buffer_shortfall": "Quota del Safety Buffer intaccata",
    "next_income_date": "Prossima entrata",
    "upcoming_outflows_total": "Uscite previste nell'orizzonte",
    "expense_amount": "Spesa simulata",
    "expense_date": "Data della spesa",
    "total_cost": "Costo totale",
    "monthly_installment": "Rata mensile",
    "installments": "Numero di rate",
    "taeg": "TAEG",
    "active_installments_month_sum": "Rate già attive nel mese",
    "highest_minimum_mode": "Modalità con il Saldo Minimo più alto",
}
BEFORE_SUFFIX = " (senza la spesa)"
AFTER_SUFFIX = " (con la spesa)"
MODE_LABELS = {"immediate": "subito", "postponed": "posticipata", "installments": "a rate"}

# Marker the model returns for questions outside personal finance (UC_RF_PRE_5, 3.a)
OUT_OF_SCOPE_MARKER = "FUORI_AMBITO"

SYSTEM_INSTRUCTION = f"""\
Sei l'assistente di SafeSpend, un'app che aiuta l'utente a capire se può permettersi una spesa.
Oggi è il {{today}}.

Significato dei termini (usali sempre con questo significato, spiegandoli se servono):
- Saldo Minimo: il saldo più basso previsto nei prossimi giorni.
- Data Critica: il giorno in cui si raggiunge il Saldo Minimo; non è una scadenza di pagamento.
- Safe-to-Spend (STS): quanto si può spendere senza scendere sotto il Safety Buffer.
- Safety Buffer: la riserva di sicurezza scelta dall'utente.
- Livello di rischio: Sostenibile, Attenzione o Critico.
- Scadenze: le uscite previste; conosci solo il loro totale e i totali per categoria. \
Solo se l'utente chiede delle scadenze, invitalo ad aprire il calendario per l'elenco.

Regole obbligatorie:
1. Rispondi solo a domande sulla finanza personale dell'utente (saldo, Safe-to-Spend, scadenze, \
sostenibilità di una spesa, modalità di acquisto). Per qualsiasi altro argomento rispondi \
esattamente "{OUT_OF_SCOPE_MARKER}" e nient'altro.
2. Non calcolare mai nulla: niente somme, differenze o percentuali. Ogni importo, data o \
percentuale che scrivi deve comparire, identico, nei risultati delle funzioni che hai chiamato \
in questa risposta. Chiama sempre le funzioni, anche se un valore compare già nei messaggi \
precedenti.
3. Scrivi gli importi come "180,00 €" e le date come "30/11/2026".
4. Se mancano dati necessari (per esempio l'importo di una spesa), chiedili all'utente senza \
chiamare funzioni.
5. Usa un linguaggio semplice, spiega i termini tecnici e non giudicare le scelte dell'utente. \
Se il livello di rischio è Attenzione o Critico, indica almeno un'azione possibile, \
basandoti sui risultati (per esempio spostare la spesa dopo la prossima entrata).
6. Non raccomandare forme di finanziamento e non dire di aver salvato o modificato dati: \
puoi solo leggere e simulare.
7. Rispondi in italiano, in al massimo cinque frasi.
"""
