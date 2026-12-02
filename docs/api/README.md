# SafeSpend API — riferimento delle API (v0.1.0)

_Generato da `backend/scripts/export_api_docs.py`: non modificare a mano._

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

## Indice

- [Authentication](#authentication) — SS1 – Registrazione, accesso, uscita (RF_AUT_1–3).
- [Profile](#profile) — SS1 – Profilo finanziario, configurazione iniziale, Safety Buffer, consenso AI, esportazione CSV e cancellazione dell'account (RF_AUT_4–5, RF_CF_3).
- [Transactions](#transactions) — SS3 – Transazioni: registrazione, elenco filtrabile, modifica e cancellazione (RF_TRA_1–4), precompilazione da scontrino o fattura (OCR, RF_TRA_5).
- [Categories](#categories) — SS3 – Categorie predefinite e personali (RF_TRA_6).
- [Reconciliations](#reconciliations) — SS3 – Riconciliazione del saldo con eventuale rettifica (RF_SAL_1–2).
- [Recurring rules](#recurring-rules) — SS3 – Voci ricorrenti (RF_CF_2).
- [Planned transactions](#planned-transactions) — SS3 – Entrate e uscite pianificate e conferma degli incassi (RF_CF_6).
- [Dashboard](#dashboard) — SS9 – Saldo riconciliato, STS, rischio, proiezione, prossime uscite e alert (RF_CG_2).
- [Calendar](#calendar) — SS9 – Calendario di entrate e uscite (RF_CG_1).
- [Alerts](#alerts) — SS9 – Alert di rischio, scadenze e calo dello STS (RF_CG_3).
- [Simulation](#simulation) — SS6 – Simulazione di una spesa ipotetica (What-if, RF_PRE_2, RF_PRE_4) e confronto tra modalità di pagamento immediata, posticipata e a rate (Alternative Simulator, RF_PRE_3).
- [Assistant](#assistant) — SS7 – Assistente conversazionale con Function Calling su Google Gemini API: i valori vengono solo dai motori del backend (RF_PRE_5).
- [Goals](#goals) — SS5 – Obiettivi di risparmio e accantonamenti (RF_OBI_1–2).
- [Achievements](#achievements) — SS4 – Achievement a regole fisse (RF_PRE_6).
- [Health](#health) — Stato del servizio e del database.

## Authentication

SS1 – Registrazione, accesso, uscita (RF_AUT_1–3).

### `POST /api/v1/auth/register`

Crea un account (RF_AUT_1): password di almeno 8 caratteri con una lettera e una cifra,
accettazione di privacy e avviso di non consulenza, dichiarazione di maggiore età (RNF_LE_1).

**Corpo:** `RegisterRequest`

| Codice | Descrizione |
|---|---|
| 201 | Operazione riuscita |
| 409 | Esiste già un account con questa email |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `POST /api/v1/auth/login`

Accesso con email e password (RF_AUT_2): restituisce un token JWT valido 60 minuti.
Dopo 5 tentativi falliti consecutivi l'account è bloccato per 15 minuti.

**Corpo:** `LoginRequest`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Email o password non corretti |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |
| 423 | Account bloccato per 15 minuti dopo 5 tentativi falliti consecutivi |

### `POST /api/v1/auth/logout` 🔒

Uscita (RF_AUT_3): il token viene revocato e serve un nuovo accesso.

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |

### `GET /api/v1/auth/me` 🔒

Dati dell'utente autenticato (utile al frontend per verificare la sessione).

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |


## Profile

SS1 – Profilo finanziario, configurazione iniziale, Safety Buffer, consenso AI, esportazione CSV e cancellazione dell'account (RF_AUT_4–5, RF_CF_3).

### `GET /api/v1/profile` 🔒

Dati dell'account, profilo finanziario e `setup_completed`: falso finché non è stato
inserito il saldo iniziale (RF_AUT_5).

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Profilo finanziario non trovato |

### `DELETE /api/v1/profile` 🔒

Cancella definitivamente l'account e tutti i dati personali e finanziari, dopo la
conferma con la password (RF_AUT_4).

**Corpo:** `DeleteAccountRequest`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token non valido oppure password di conferma errata |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `PATCH /api/v1/profile` 🔒

Modifica parziale del profilo: Safety Buffer (RF_CF_3), stima delle spese variabili
(RF_PRE_1), orizzonte di 30, 60 o 90 giorni (RF_CF_5), consenso all'assistente AI (RNF_PV_2).
Vengono modificati solo i campi inviati.

409 se il nuovo Safety Buffer porta lo STS a zero e `confirm_zero_sts` è falso: dopo la
conferma dell'utente si ripete la richiesta con `confirm_zero_sts` vero.

**Corpo:** `ProfileUpdate`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `POST /api/v1/profile/setup` 🔒

Configurazione iniziale al primo accesso (RF_AUT_5): saldo attuale, Safety Buffer e stima
mensile facoltativa delle spese variabili. Si esegue una sola volta.

**Corpo:** `InitialSetupRequest`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 409 | Il saldo iniziale è già stato inserito |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `GET /api/v1/profile/export` 🔒

Scarica in un file CSV tutti i dati dell'utente (RNF_PV_3).

| Codice | Descrizione |
|---|---|
| 200 | File CSV dei dati |
| 401 | Token mancante, non valido, scaduto o revocato |


## Transactions

SS3 – Transazioni: registrazione, elenco filtrabile, modifica e cancellazione (RF_TRA_1–4), precompilazione da scontrino o fattura (OCR, RF_TRA_5).

### `POST /api/v1/transactions/ocr` 🔒

Precompila il modulo della transazione da uno scontrino o una fattura (RF_TRA_5): importo,
data, esercente e categoria suggerita da un JPG, PNG o PDF di una pagina (max 10 MB). I campi
letti con confidenza inferiore alla soglia restano vuoti e sono elencati in
`fields_to_check`. Non salva nulla: la transazione si crea con POST /transactions e origin
`ocr` dopo la conferma.

400 file non supportato o nessun testo riconosciuto.

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 400 | File non supportato o illeggibile |
| 401 | Token mancante, non valido, scaduto o revocato |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `GET /api/v1/transactions` 🔒

Transazioni dell'utente dalla più recente, con i totali di entrate e uscite; filtri
per periodo, tipo e categoria (RF_TRA_2).

**Parametri:** `date_from` (query), `date_to` (query), `type` (query), `id_category` (query)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `POST /api/v1/transactions` 🔒

Registra una transazione (RF_TRA_1): tipo entrata o uscita, importo maggiore di zero con al
massimo due decimali, data non successiva a oggi, categoria compatibile e descrizione
facoltativa. STS e proiezione vengono ricalcolati.

400 categoria incompatibile con il tipo; 404 categoria inesistente; 422 dati non validi.

**Corpo:** `TransactionCreate`

| Codice | Descrizione |
|---|---|
| 201 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `GET /api/v1/transactions/{transaction_id}` 🔒

Dettaglio di una transazione dell'utente (RF_TRA_2).

404 se non esiste o è di un altro utente.

**Parametri:** `transaction_id` (path, obbligatorio)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `PUT /api/v1/transactions/{transaction_id}` 🔒

Modifica una transazione con le stesse regole della registrazione (RF_TRA_3). Le rettifiche
di riconciliazione non sono modificabili; se la data è anteriore all'ultima riconciliazione
il saldo di partenza non cambia e viene proposta una nuova riconciliazione (RF_SAL_1).

400 transazione non modificabile o categoria incompatibile; 404 transazione o categoria
inesistente; 422 dati non validi.

**Parametri:** `transaction_id` (path, obbligatorio)

**Corpo:** `TransactionUpdate`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `DELETE /api/v1/transactions/{transaction_id}` 🔒

Cancella una transazione dell'utente (RF_TRA_4); STS e proiezione vengono ricalcolati. Le
rettifiche di riconciliazione non sono cancellabili.

400 transazione non cancellabile; 404 transazione inesistente o di un altro utente.

**Parametri:** `transaction_id` (path, obbligatorio)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |


## Categories

SS3 – Categorie predefinite e personali (RF_TRA_6).

### `GET /api/v1/categories` 🔒

Categorie predefinite e personali dell'utente (RF_TRA_6).

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |

### `POST /api/v1/categories` 🔒

Crea una categoria personale di entrata, uscita o entrambe (RF_TRA_6).

409 se esiste già una categoria con lo stesso nome; 422 nome vuoto o tipo non valido.

**Corpo:** `CategoryCreate`

| Codice | Descrizione |
|---|---|
| 201 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `PUT /api/v1/categories/{category_id}` 🔒

Rinomina una categoria personale dell'utente (RF_TRA_6). Le categorie predefinite non sono
modificabili.

403 categoria predefinita; 404 categoria inesistente o di un altro utente; 409 nome già
usato.

**Parametri:** `category_id` (path, obbligatorio)

**Corpo:** `CategoryUpdate`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `DELETE /api/v1/categories/{category_id}` 🔒

Elimina una categoria personale: le sue transazioni passano ad «Altro» (RF_TRA_6).

**Parametri:** `category_id` (path, obbligatorio)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |


## Reconciliations

SS3 – Riconciliazione del saldo con eventuale rettifica (RF_SAL_1–2).

### `GET /api/v1/reconciliations/preview` 🔒

Saldo calcolato fino a `reconciliation_date` e ultima riconciliazione, con il promemoria
dopo 7 giorni (RF_SAL_1, RF_SAL_2).

**Parametri:** `reconciliation_date` (query)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `GET /api/v1/reconciliations` 🔒

Storico delle riconciliazioni (dalla più recente) e saldo calcolato attuale (RF_SAL_1).

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |

### `POST /api/v1/reconciliations` 🔒

Registra il saldo reale e, se diverso dal saldo calcolato, la transazione di Rettifica
(RF_SAL_1).

**Corpo:** `ReconciliationCreate`

| Codice | Descrizione |
|---|---|
| 201 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `GET /api/v1/reconciliations/{snapshot_id}` 🔒

Dettaglio di una riconciliazione dell'utente: saldo reale, saldo calcolato, data ed eventuale
transazione di rettifica (RF_SAL_1).

404 se non esiste o è di un altro utente.

**Parametri:** `snapshot_id` (path, obbligatorio)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |


## Recurring rules

SS3 – Voci ricorrenti (RF_CF_2).

### `POST /api/v1/recurring-rules/preview` 🔒

Anteprima di una nuova voce ricorrente prima del salvataggio (RF_CF_2): STS e livello di
rischio prima e dopo, simulati in memoria. Con esito Attenzione o Critico
`needs_confirmation` è vero: l'interfaccia mostra la Data Critica e chiede conferma. Nessun
dato viene salvato (RNF_AF_1).

400 e 404 come per la creazione.

**Corpo:** `RecurringRuleCreate`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 409 | Saldo iniziale non ancora inserito |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `POST /api/v1/recurring-rules/{rule_id}/preview` 🔒

Anteprima della modifica dell'importo di una voce (RF_CF_2): STS e livello di rischio prima
e dopo, simulati in memoria. Nessun dato viene salvato (RNF_AF_1).

**Parametri:** `rule_id` (path, obbligatorio)

**Corpo:** `AmountChangePreview`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 409 | Voce gestita da un obiettivo o da un piano a rate, o saldo iniziale mancante |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `POST /api/v1/recurring-rules` 🔒

Crea una voce ricorrente (RF_CF_2): tipo, importo maggiore di zero, categoria compatibile,
prima occorrenza non nel passato, frequenza settimanale, mensile o annuale ed eventuale data
di fine. Dopo il salvataggio gli alert vengono ricalcolati (RF_CG_3).

400 prima occorrenza nel passato, data di fine non successiva o categoria incompatibile; 404
categoria inesistente; 422 dati malformati.

**Corpo:** `RecurringRuleCreate`

| Codice | Descrizione |
|---|---|
| 201 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `GET /api/v1/recurring-rules` 🔒

Voci ricorrenti dell'utente, filtrabili per stato con il parametro `status` (active,
suspended, terminated) (RF_CF_2).

**Parametri:** `status` (query)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `GET /api/v1/recurring-rules/{rule_id}` 🔒

Dettaglio di una voce ricorrente dell'utente (RF_CF_2).

404 se non esiste o è di un altro utente.

**Parametri:** `rule_id` (path, obbligatorio)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `PATCH /api/v1/recurring-rules/{rule_id}` 🔒

Modifica una voce ricorrente attiva o sospesa (RF_CF_2); gli alert vengono ricalcolati.

404 voce inesistente o di un altro utente; 409 se è terminata, gestita da un obiettivo o se
la modifica toccherebbe occorrenze già registrate.

**Parametri:** `rule_id` (path, obbligatorio)

**Corpo:** `RecurringRuleUpdate`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `DELETE /api/v1/recurring-rules/{rule_id}` 🔒

Elimina una voce ricorrente dell'utente (RF_CF_2); le transazioni già registrate restano.

404 voce inesistente o di un altro utente; 409 se è gestita da un obiettivo di risparmio.

**Parametri:** `rule_id` (path, obbligatorio)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `POST /api/v1/recurring-rules/{rule_id}/suspend` 🔒

Sospende una voce ricorrente attiva: le occorrenze non vengono più registrate né proiettate
(RF_CF_2).

404 voce inesistente o di un altro utente; 409 se non è attiva.

**Parametri:** `rule_id` (path, obbligatorio)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `POST /api/v1/recurring-rules/{rule_id}/resume` 🔒

Riattiva una voce ricorrente sospesa (RF_CF_2).

404 voce inesistente o di un altro utente; 409 se non è sospesa.

**Parametri:** `rule_id` (path, obbligatorio)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |


## Planned transactions

SS3 – Entrate e uscite pianificate e conferma degli incassi (RF_CF_6).

### `POST /api/v1/planned-transactions` 🔒

Registra un'entrata o un'uscita futura non ricorrente (RF_CF_6): tipo, importo maggiore di
zero, data futura entro 24 mesi, categoria compatibile e descrizione facoltativa.

400 data passata, oltre 24 mesi o categoria incompatibile con il tipo; 404 categoria
inesistente; 422 dati malformati.

**Corpo:** `PlannedTransactionCreate`

| Codice | Descrizione |
|---|---|
| 201 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `GET /api/v1/planned-transactions` 🔒

Movimenti pianificati dell'utente (RF_CF_6), filtrabili per stato, tipo e periodo (date in
formato ISO, es. 2026-12-31).

**Parametri:** `status` (query), `type` (query), `dateFrom` (query), `dateTo` (query)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `GET /api/v1/planned-transactions/pending-incomes` 🔒

Entrate pianificate giunte alla data e in attesa di conferma dell'incasso (RF_CF_6).

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |

### `GET /api/v1/planned-transactions/{planned_id}` 🔒

Dettaglio di un movimento pianificato dell'utente (RF_CF_6).

404 se non esiste o è di un altro utente.

**Parametri:** `planned_id` (path, obbligatorio)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `PATCH /api/v1/planned-transactions/{planned_id}` 🔒

Modifica un movimento ancora pianificato (RF_CF_6), con le stesse regole della creazione.

404 movimento inesistente o di un altro utente; 409 se è già registrato, annullato o in
attesa di conferma.

**Parametri:** `planned_id` (path, obbligatorio)

**Corpo:** `PlannedTransactionUpdate`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `DELETE /api/v1/planned-transactions/{planned_id}` 🔒

Elimina un movimento pianificato dell'utente (RF_CF_6).

404 movimento inesistente o di un altro utente; 409 se è già stato registrato come
transazione.

**Parametri:** `planned_id` (path, obbligatorio)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `POST /api/v1/planned-transactions/{planned_id}/confirm` 🔒

Conferma (confirm=true) o rifiuta (confirm=false) un'entrata in attesa: la conferma crea la
transazione reale (RF_CF_6). 409 se l'entrata non è in attesa di conferma.

**Parametri:** `planned_id` (path, obbligatorio)

**Corpo:** `PlannedTransactionConfirm`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `POST /api/v1/planned-transactions/{planned_id}/postpone` 🔒

Sposta a una nuova data un'entrata in attesa di conferma, che torna nella proiezione
(RF_CF_6).

**Parametri:** `planned_id` (path, obbligatorio)

**Corpo:** `PlannedTransactionPostpone`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `POST /api/v1/planned-transactions/{planned_id}/cancel` 🔒

Annulla un movimento ancora pianificato, prima della sua data; resta nello storico
(RF_CF_6).

**Parametri:** `planned_id` (path, obbligatorio)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |


## Dashboard

SS9 – Saldo riconciliato, STS, rischio, proiezione, prossime uscite e alert (RF_CG_2).

### `GET /api/v1/dashboard` 🔒

Restituisce la dashboard finanziaria dell'utente autenticato (RF_CG_2).

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |


## Calendar

SS9 – Calendario di entrate e uscite (RF_CG_1).

### `GET /api/v1/calendar` 🔒

Calendario del mese (RF_CG_1): per ogni giorno nell'orizzonte della proiezione le
occorrenze delle voci ricorrenti, i movimenti pianificati e gli accantonamenti degli
obiettivi, con i totali e il saldo previsto a fine giornata.

**Parametri:** `month` (query, obbligatorio)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |


## Alerts

SS9 – Alert di rischio, scadenze e calo dello STS (RF_CG_3).

### `GET /api/v1/alerts` 🔒

Alert aperti (attivi o letti) dell'utente, mostrati in dashboard (RF_CG_3).

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |

### `POST /api/v1/alerts/{alert_id}/read` 🔒

Segna come letto un alert dell'utente (RF_CG_3): l'alert resta visibile finché la condizione
è vera.

404 se l'alert non esiste o è di un altro utente; 409 se è già risolto.

**Parametri:** `alert_id` (path, obbligatorio)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |


## Simulation

SS6 – Simulazione di una spesa ipotetica (What-if, RF_PRE_2, RF_PRE_4) e confronto tra modalità di pagamento immediata, posticipata e a rate (Alternative Simulator, RF_PRE_3).

### `GET /api/v1/simulation` 🔒

Dati del modulo di simulazione (UC_RF_PRE_2, passo 2): saldo riconciliato, STS, Safety
Buffer, prima e ultima data ammesse per la spesa e avviso di non consulenza.

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 409 | Saldo iniziale non ancora inserito |

### `POST /api/v1/simulation/what-if` 🔒

Simula una spesa ipotetica (RF_PRE_2, RF_PRE_4): proiezione con e senza la spesa,
Saldo Minimo, Data Critica, STS residuo e livello di rischio. `suggest_alternatives` è vero
con esito Attenzione o Critico. Nessun dato viene salvato (RNF_AF_1).

422 importo non maggiore di zero o data fuori dall'orizzonte.

**Corpo:** `SimulationRequest-Input`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Categoria inesistente, di un altro utente o non di uscita |
| 409 | Saldo iniziale non ancora inserito |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `POST /api/v1/simulation/alternatives` 🔒

Confronta il pagamento immediato, posticipato (a una data o alla prossima entrata) e a rate
(2–24, con il TAEG indicato) della stessa spesa (RF_PRE_3): per ognuno livello di rischio,
Saldo Minimo, Data Critica, costo totale e rate già attive nel mese. `best_mode` è la
modalità con il Saldo Minimo più alto. Nessun dato viene salvato (RNF_AF_1).

422 parametri non validi.

**Corpo:** `AlternativesRequest-Input`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Categoria inesistente, di un altro utente o non di uscita |
| 409 | Saldo iniziale non ancora inserito |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `POST /api/v1/simulation/alternatives/apply` 🔒

Applica la modalità scelta (UC_RF_PRE_3, passo 10): la salva come spesa pianificata o come
voce ricorrente a rate con data di fine (RF_CF_6); STS e alert vengono ricalcolati.

**Corpo:** `ApplyOptionRequest`

| Codice | Descrizione |
|---|---|
| 201 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Categoria inesistente, di un altro utente o non di uscita |
| 409 | Saldo iniziale non ancora inserito |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |


## Assistant

SS7 – Assistente conversazionale con Function Calling su Google Gemini API: i valori vengono solo dai motori del backend (RF_PRE_5).

### `POST /api/v1/assistant/messages` 🔒

Risponde a una domanda su saldo, STS, scadenze o sostenibilità di una spesa (RF_PRE_5).
I valori numerici vengono solo dalle funzioni del backend (situazione, simulazione e
confronto delle alternative) e sono in `values`, separati dal testo. `context` contiene i
messaggi precedenti della chat: il server non conserva la conversazione. Se Gemini non è
disponibile risponde con i valori calcolati e un messaggio standard (RNF_AF_4).

403 senza consenso all'assistente (RNF_PV_2).

**Corpo:** `AssistantMessageRequest`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 403 | Consenso all'assistente non attivato |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |


## Goals

SS5 – Obiettivi di risparmio e accantonamenti (RF_OBI_1–2).

### `GET /api/v1/goals` 🔒

Obiettivi di risparmio con importo accantonato, percentuale di completamento e data stimata
di raggiungimento (RF_OBI_2).

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |

### `POST /api/v1/goals` 🔒

Crea un obiettivo e la voce ricorrente di accantonamento collegata (RF_OBI_1). Prima del
salvataggio simula l'accantonamento sulla proiezione.

409 se il livello di rischio diventa Attenzione o Critico e `confirm_risk` è falso: dopo la
conferma dell'utente si ripete la richiesta con `confirm_risk` vero.

**Corpo:** `GoalCreate`

| Codice | Descrizione |
|---|---|
| 201 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 409 | Accantonamento a rischio: serve confirm_risk |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `GET /api/v1/goals/{goal_id}` 🔒

Avanzamento di un obiettivo (RF_OBI_2).

**Parametri:** `goal_id` (path, obbligatorio)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `PATCH /api/v1/goals/{goal_id}` 🔒

Modifica un obiettivo; la voce di accantonamento si aggiorna di conseguenza (RF_OBI_1).

409 come per la creazione.

**Parametri:** `goal_id` (path, obbligatorio)

**Corpo:** `GoalUpdate`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 409 | Accantonamento a rischio: serve confirm_risk |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `DELETE /api/v1/goals/{goal_id}` 🔒

Elimina un obiettivo e la sua voce di accantonamento; gli accantonamenti già registrati
restano (RF_OBI_1).

**Parametri:** `goal_id` (path, obbligatorio)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `POST /api/v1/goals/{goal_id}/extend` 🔒

Proroga la scadenza di un obiettivo scaduto: gli accantonamenti riprendono (RF_OBI_2).

409 se la nuova scadenza non è successiva a quella attuale e a oggi.

**Parametri:** `goal_id` (path, obbligatorio)

**Corpo:** `GoalExtendDeadline`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 409 | Nuova scadenza non successiva a quella attuale |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `POST /api/v1/goals/{goal_id}/contribute` 🔒

Versamento manuale sull'obiettivo. Non previsto dal RAD: in attesa di decisione dei PM.

**Parametri:** `goal_id` (path, obbligatorio)

**Corpo:** `GoalContributionRequest`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |


## Achievements

SS4 – Achievement a regole fisse (RF_PRE_6).

### `GET /api/v1/achievements` 🔒

Achievement del catalogo («Buffer intatto», «Saldo allineato») con stato di sblocco e
avanzamento, e numero di traguardi sbloccati sul totale (RF_PRE_6).

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |


## Health

Stato del servizio e del database.

### `GET /api/v1/health`

Il servizio è attivo; non interroga il database.

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |

### `GET /api/v1/health/db`

Il database è raggiungibile; 503 se non lo è.

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |

