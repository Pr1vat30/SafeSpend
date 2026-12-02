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
- Le simulazioni (`/simulation`, `/alternatives`) non salvano alcun dato (RNF_AF_1).

## Indice

- [Autenticazione](#autenticazione) — SS1 – Registrazione, accesso, uscita (RF_AUT_1–3).
- [Profilo](#profilo) — SS1 – Profilo finanziario, configurazione iniziale, Safety Buffer, consenso AI, esportazione CSV e cancellazione dell'account (RF_AUT_4–5, RF_CF_3).
- [Transactions](#transactions) — SS3 – Transazioni: registrazione, elenco filtrabile, modifica e cancellazione (RF_TRA_1–4).
- [Categories](#categories) — SS3 – Categorie predefinite e personali (RF_TRA_6).
- [Reconciliations](#reconciliations) — SS2 – Riconciliazione del saldo con eventuale rettifica (RF_SAL_1–2).
- [Recurring rules](#recurring-rules) — SS3 – Voci ricorrenti (RF_CF_2).
- [Planned transactions](#planned-transactions) — SS3 – Entrate e uscite pianificate e conferma degli incassi (RF_CF_6).
- [Dashboard](#dashboard) — SS9 – Saldo riconciliato, STS, rischio, proiezione, prossime uscite e alert (RF_CG_2).
- [Calendar](#calendar) — SS9 – Calendario di entrate e uscite (RF_CG_1).
- [Alerts](#alerts) — SS9 – Alert di rischio, scadenze e calo dello STS (RF_CG_3).
- [Simulazione](#simulazione) — SS6 – Simulazione di una spesa ipotetica (What-if, RF_PRE_2, RF_PRE_4).
- [alternatives](#alternatives) — SS6 – Confronto tra modalità di pagamento: immediata, posticipata, a rate (RF_PRE_3).
- [Goals](#goals) — SS5 – Obiettivi di risparmio (RF_OBI_1–2).
- [Achievements](#achievements) — SS4 – Achievement a regole fisse (RF_PRE_6).
- [Health](#health) — Stato del servizio e del database.

## Autenticazione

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


## Profilo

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

SS3 – Transazioni: registrazione, elenco filtrabile, modifica e cancellazione (RF_TRA_1–4).

### `GET /api/v1/transactions` 🔒

Transactions of the current user, most recent first, with income/expense totals.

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

Default categories plus the custom ones of the current user.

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

Delete a custom category: its transactions are reassigned to «Altro».

**Parametri:** `category_id` (path, obbligatorio)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |


## Reconciliations

SS2 – Riconciliazione del saldo con eventuale rettifica (RF_SAL_1–2).

### `GET /api/v1/reconciliations/preview` 🔒

Calculated balance up to `reconciliation_date` and the latest reconciliation snapshot.

**Parametri:** `reconciliation_date` (query)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `GET /api/v1/reconciliations` 🔒

Reconciliation history of the current user (newest first) and current calculated balance.

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |

### `POST /api/v1/reconciliations` 🔒

Record a balance snapshot and, if needed, an adjustment transaction.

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

Filters are optional; dates use the ISO format (2026-12-31).

**Parametri:** `status` (query), `type` (query), `dateFrom` (query), `dateTo` (query)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `GET /api/v1/planned-transactions/pending-incomes` 🔒

List pending confirmation incomes for the current user.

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

Confirm (confirm=true) or reject (confirm=false) a pending income.

**Parametri:** `planned_id` (path, obbligatorio)

**Corpo:** `PlannedTransactionConfirm`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `POST /api/v1/planned-transactions/{planned_id}/postpone` 🔒

Move a pending income to a new date ("Conferma l'incasso o sposta la data").

**Parametri:** `planned_id` (path, obbligatorio)

**Corpo:** `PlannedTransactionPostpone`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `POST /api/v1/planned-transactions/{planned_id}/cancel` 🔒

Cancel a transaction that is still planned (before its date).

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

Recurring and planned incomes, expenses and goal allocations of the days of the month in
the projection horizon, by day, with the expected end-of-day balance.

**Parametri:** `month` (query, obbligatorio)

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |


## Alerts

SS9 – Alert di rischio, scadenze e calo dello STS (RF_CG_3).

### `GET /api/v1/alerts` 🔒

The open (active or read) alerts of the user, for the dashboard.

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


## Simulazione

SS6 – Simulazione di una spesa ipotetica (What-if, RF_PRE_2, RF_PRE_4).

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


## alternatives

SS6 – Confronto tra modalità di pagamento: immediata, posticipata, a rate (RF_PRE_3).

### `POST /api/v1/alternatives/simulate`

Confronta acquisto immediato, posticipato e a rate con calcolo del TAEG (RF_PRE_3).

**Corpo:** `AlternativeSimulationRequest`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |


## Goals

SS5 – Obiettivi di risparmio (RF_OBI_1–2).

### `GET /api/v1/goals` 🔒

Obiettivi di risparmio dell'utente con importo accantonato, percentuale di completamento e
data stimata di raggiungimento (RF_OBI_2).

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |

### `POST /api/v1/goals` 🔒

Crea un obiettivo di risparmio e la voce ricorrente di accantonamento collegata (RF_OBI_1).
Prima del salvataggio simula l'accantonamento sulla proiezione: se porta il saldo sotto il
Safety Buffer, la risposta contiene l'avviso nel campo `buffer_warning`.

422 dati non validi (importo, scadenza, frequenza).

**Corpo:** `GoalCreateDTO`

| Codice | Descrizione |
|---|---|
| 201 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `PATCH /api/v1/goals/{goal_id}` 🔒

Modifica nome, importo, scadenza o accantonamento di un obiettivo dell'utente (RF_OBI_1).

400 accantonamento superiore all'importo da raggiungere; 404 obiettivo inesistente o di un
altro utente; 422 dati non validi.

**Parametri:** `goal_id` (path, obbligatorio)

**Corpo:** `GoalUpdateDTO`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `DELETE /api/v1/goals/{goal_id}` 🔒

Elimina un obiettivo dell'utente e interrompe gli accantonamenti collegati (RF_OBI_1).
Risposta 204 senza contenuto.

404 obiettivo inesistente o di un altro utente.

**Parametri:** `goal_id` (path, obbligatorio)

| Codice | Descrizione |
|---|---|
| 204 | Operazione riuscita, nessun contenuto |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `POST /api/v1/goals/{goal_id}/contribute` 🔒

Registra un versamento manuale sull'obiettivo e ne aggiorna l'avanzamento; al raggiungimento
dell'importo l'obiettivo risulta completato (RF_OBI_2).

404 obiettivo inesistente o di un altro utente; 422 importo non valido.

**Parametri:** `goal_id` (path, obbligatorio)

**Corpo:** `GoalContributionDTO`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |

### `POST /api/v1/goals/{goal_id}/extend` 🔒

Proroga la scadenza di un obiettivo scaduto o non ancora raggiunto (RF_OBI_2).

404 obiettivo inesistente o di un altro utente; 409 se la nuova scadenza non è successiva a
quella attuale.

**Parametri:** `goal_id` (path, obbligatorio)

**Corpo:** `GoalExtendDeadlineDTO`

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |
| 404 | Risorsa inesistente o appartenente a un altro utente |
| 422 | Dati della richiesta non validi: `data` elenca i campi errati |


## Achievements

SS4 – Achievement a regole fisse (RF_PRE_6).

### `GET /api/v1/achievements` 🔒

Achievement dell'utente con stato di sblocco e avanzamento (RF_PRE_6): «Buffer intatto» e
«Saldo allineato», verificati con regole fisse; restituisce anche il numero di traguardi
sbloccati sul totale.

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |
| 401 | Token mancante, non valido, scaduto o revocato |


## Health

Stato del servizio e del database.

### `GET /api/v1/health`

The process is up. Does not touch the database.

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |

### `GET /api/v1/health/db`

The database is reachable.

| Codice | Descrizione |
|---|---|
| 200 | Operazione riuscita |

