# Manuale di installazione – SafeSpend

| Riferimento | C13_MI |
|---|---|
| Versione | 0.1 |
| Data | 04/12/2026 |
| Destinatario | Prof.ssa Filomena Ferrucci, Prof. Fabio Palomba |
| Presentato da | Team C13 |
| Approvato da | -- |

### Revision History

| Data | Versione | Autori | Descrizione |
|---|---|---|---|
| 04/12/2026 | 0.1 | SN | Prima stesura, derivata dal README del repository e verificata con un'installazione completa in Docker |

### Sommario

1. [Scopo del documento](#1-scopo-del-documento)
2. [Cosa si installa](#2-cosa-si-installa)
3. [Requisiti](#3-requisiti)
4. [Installazione con Docker (consigliata)](#4-installazione-con-docker-consigliata)
5. [Configurazione](#5-configurazione)
6. [Dati dimostrativi](#6-dati-dimostrativi)
7. [Verifica dell'installazione](#7-verifica-dellinstallazione)
8. [Gestione del sistema installato](#8-gestione-del-sistema-installato)
9. [Backup, ripristino e azzeramento dei dati](#9-backup-ripristino-e-azzeramento-dei-dati)
10. [Installazione per lo sviluppo](#10-installazione-per-lo-sviluppo)
11. [Disinstallazione](#11-disinstallazione)
12. [Risoluzione dei problemi](#12-risoluzione-dei-problemi)
13. [Limiti noti](#13-limiti-noti)

---

## 1. Scopo del documento

Il manuale spiega come installare, configurare, avviare, verificare e mantenere SafeSpend su un computer
Windows, macOS o Linux. Si rivolge a chi deve eseguire il sistema (docenti, revisori, Team Member) e non
richiede di conoscere il codice.

Il manuale soddisfa il requisito **RNF_PK_1** (consegna come repository con `docker-compose.yml`, `.env.example`
senza segreti, istruzioni di avvio e comando di seed) e descrive come si rispettano RNF_SE_4 (segreti solo in
variabili d'ambiente) e RNF_AF_6 (Scheduler giornaliero).

| Documento | Contenuto collegato |
|---|---|
| `README.md` (radice del repository) | Riferimento rapido in inglese, da cui questo manuale è derivato |
| `CONTRIBUTING.md` | Flusso di lavoro del team su GitHub (branch, pull request, CI) |
| C13_SDD, capitolo 3 | Architettura e diagramma di deployment |
| C13_MU | Manuale d'uso: come usare le funzionalità una volta installato il sistema |
| `docs/api` | Documentazione completa delle API |

---

## 2. Cosa si installa

SafeSpend è un *Modular Monolith* (RNF_MA_1) eseguito come insieme di container Docker, descritti in
`docker-compose.yml`. Un solo comando li costruisce e li avvia nell'ordine corretto.

```
Browser ──▶ frontend (Next.js, porta 3000)
               │ HTTP, JSON
               ▼
            backend (FastAPI, porta 8000) ──▶ Google Gemini API (solo assistente, se configurato)
               │
               ▼
            db (PostgreSQL 18, porta 5433) ◀── scheduler (una volta al giorno)
               ▲
            db-init (applica lo schema a ogni avvio, poi termina)
               ▲
            seed (carica gli utenti dimostrativi mancanti, poi termina)
```

| Servizio | Porta sul computer | Cosa fa | Quando gira |
|---|---|---|---|
| `db` | 5433 | Database PostgreSQL 18. I dati sono nel volume Docker `safespend_pgdata`, non nel container. | Sempre |
| `db-init` | — | Applica `database/schema.sql`: crea solo tabelle, indici, categorie predefinite e achievement mancanti, senza mai cancellare dati. | A ogni avvio, poi termina con codice 0 |
| `seed` | — | Carica i quattro utenti dimostrativi degli scenari del RAD (RNF_PK_1, sezione 6), stessa immagine del backend. Un utente che esiste già viene saltato. | A ogni avvio, dopo `db-init`; poi termina con codice 0 |
| `backend` | 8000 | API REST (FastAPI): autenticazione, transazioni, Cash Flow Engine, simulazioni, alert, assistente, OCR degli scontrini (Tesseract 5 e Poppler sono già nell'immagine). | Sempre |
| `scheduler` | — | Scheduler giornaliero (RNF_AF_6), stessa immagine del backend. All'avvio recupera i giorni persi mentre il sistema era spento, poi lavora ogni giorno alle 00:05 (ora di Roma): occorrenze delle voci ricorrenti, movimenti pianificati, obiettivi, alert e achievement. Ogni occorrenza è registrata al più una volta. | Sempre |
| `frontend` | 3000 | Interfaccia web (Next.js, React, TypeScript) | Sempre |
| `db-backup`, `db-restore` | — | Strumenti di backup e ripristino | Solo su richiesta (sezione 9) |

L'avvio segue questo ordine, controllato dai *health check*: `db` pronto → `db-init` completato →
`seed` completato → `backend` (lo `scheduler` parte già dopo `db-init`) → `frontend`, dopo che il backend
risponde. Tutti i servizi permanenti hanno
`restart: unless-stopped`: ripartono da soli quando si riavvia Docker.

---

## 3. Requisiti

### 3.1 Hardware e rete

| Risorsa | Requisito |
|---|---|
| Spazio su disco | Circa 3 GB per le immagini (misurate: backend 814 MB, stessa immagine anche per lo scheduler; PostgreSQL 701 MB; frontend 330 MB), più la cache di build e i dati |
| Memoria | Quella richiesta da Docker Desktop; il sistema è pensato per una singola istanza con fino a 50 utenti attivi (RNF_SCA_1) |
| Porte libere | 3000, 8000 e 5433 (modificabili, sezione 5.1) |
| Internet | Necessario al primo avvio (download delle immagini e delle dipendenze) e per l'assistente AI (Google Gemini API). Il resto funziona senza rete |

### 3.2 Software

Per l'installazione con Docker servono solo **Git** e **Docker**.

| Software | Versione | macOS | Windows | Linux |
|---|---|---|---|---|
| Git | recente | `brew install git` o Xcode Command Line Tools | [git-scm.com](https://git-scm.com/download/win) o `winget install Git.Git` | `sudo apt install git` |
| Docker con Docker Compose | Compose **2.24 o successivo** (serve per `env_file` facoltativo) | [Docker Desktop per Mac](https://docs.docker.com/desktop/setup/install/mac-install/) | [Docker Desktop per Windows](https://docs.docker.com/desktop/setup/install/windows-install/) (backend WSL 2) | [Docker Engine e plugin Compose](https://docs.docker.com/engine/install/) |

Controllo delle versioni:

```bash
git --version
```

```bash
docker compose version
```

Solo per lo sviluppo senza Docker (sezione 10) servono anche:

| Software | Versione | Uso |
|---|---|---|
| uv | 0.5 o successiva | Ambiente Python del backend; installa da solo Python 3.12 |
| Node.js | 20.9 o successiva (consigliata 22 LTS, come nel Dockerfile e nella CI) | Frontend |
| PostgreSQL | 18 | Solo se non si usa il database in Docker |
| Tesseract 5 con lingua italiana, Poppler | — | Solo per provare l'OCR fuori da Docker |

---

## 4. Installazione con Docker (consigliata)

### 4.1 Scaricare il codice

```bash
git clone https://github.com/Pr1vat30/SafeSpend.git
```

```bash
cd SafeSpend
```

Per installare esattamente la versione consegnata, passare al tag della consegna:

```bash
git checkout v1.0.0
```

### 4.2 Configurare (facoltativo)

Il sistema parte anche senza alcun file di configurazione: ogni valore ha un default. Servono configurazioni
solo per:

- **abilitare l'assistente AI**: chiave Gemini in `backend/.env` (sezione 5.2);
- **cambiare le porte** se sono già occupate: `.env` nella radice (sezione 5.1);
- **un'installazione non di prova**: una chiave JWT propria in `backend/.env` (sezione 5.2).

macOS e Linux:

```bash
cp .env.example .env
```

```bash
cp backend/.env.example backend/.env
```

Windows (PowerShell):

```powershell
Copy-Item .env.example .env
```

```powershell
Copy-Item backend\.env.example backend\.env
```

I file `.env` sono esclusi da git (`.gitignore`): le chiavi inserite non finiscono mai nel repository (RNF_SE_4).

### 4.3 Avviare

Dalla radice del repository, con Docker Desktop **in esecuzione**:

```bash
docker compose up -d --build
```

Il primo avvio richiede alcuni minuti (download delle immagini, installazione delle dipendenze, build del
frontend). Gli avvii successivi riusano la cache e durano pochi secondi.

Cosa succede, nell'ordine:

1. viene creato il volume `safespend_pgdata` (solo la prima volta) e parte PostgreSQL;
2. `db-init` applica lo schema: 12 tabelle, categorie predefinite e achievement; poi termina;
3. `seed` carica gli utenti dimostrativi che mancano (sezione 6); poi termina;
4. partono il backend e lo scheduler; lo scheduler esegue subito un primo ciclo;
5. quando il backend risponde al controllo di salute parte il frontend.

Per attendere che tutto sia pronto prima di proseguire si può usare:

```bash
docker compose up -d --build --wait
```

### 4.4 Aprire l'applicazione

| Indirizzo | Contenuto |
|---|---|
| http://localhost:3000 | Applicazione web |
| http://localhost:8000/docs | Documentazione interattiva delle API (Swagger UI) |
| http://localhost:8000/redoc | Documentazione delle API (ReDoc) |
| http://localhost:8000/api/v1/health | Il backend è attivo |
| http://localhost:8000/api/v1/health/db | Il backend raggiunge il database (503 se non lo raggiunge) |

Per una prova immediata caricare i dati dimostrativi (sezione 6) e accedere con uno degli utenti di esempio.

---

## 5. Configurazione

Ci sono tre file di configurazione, ognuno con un modello `.example` nel repository.

| File | Letto da | Contenuto |
|---|---|---|
| `.env` (radice) | Docker Compose | Credenziali del database e porte |
| `backend/.env` | backend e scheduler | Impostazioni dell'applicazione: JWT, Gemini, OCR, previsione |
| `frontend/.env.local` | frontend, solo nello sviluppo locale | Indirizzo del backend |

Dopo ogni modifica, ricreare i container interessati:

```bash
docker compose up -d --build
```

### 5.1 `.env` (Docker Compose)

| Variabile | Default | Descrizione |
|---|---|---|
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `postgres` / `postgres` / `safespend` | Credenziali del database. Valgono solo alla **prima** creazione del volume: per cambiarle dopo serve azzerare il database (sezione 9.3) |
| `DB_PORT` | `5433` | Porta del database sul computer; diversa da 5432 per non scontrarsi con un PostgreSQL locale |
| `BACKEND_PORT` | `8000` | Porta delle API |
| `FRONTEND_PORT` | `3000` | Porta dell'applicazione web |

Il frontend incorpora l'indirizzo del backend (`http://localhost:${BACKEND_PORT}`) **durante la build**, e il
backend accetta richieste dall'origine `http://localhost:${FRONTEND_PORT}` (CORS). Cambiando una porta, quindi,
bisogna sempre ricostruire con `docker compose up -d --build`.

### 5.2 `backend/.env` (applicazione)

| Variabile | Default | Descrizione |
|---|---|---|
| `ENVIRONMENT` | `development` | Etichetta dell'ambiente |
| `DEBUG` | `false` | Modalità di debug di FastAPI |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | Origini ammesse; in Docker è impostata automaticamente dalla porta del frontend |
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@localhost:5433/safespend` | Usata solo fuori da Docker: in Docker è sempre impostata verso il servizio `db` |
| `JWT_SECRET_KEY` | chiave di sviluppo non sicura | Chiave di firma dei token di accesso (RNF_SE_1). **Da cambiare** in ogni installazione non di prova |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Durata della sessione (RNF_SE_1) |
| `OCR_MIN_CONFIDENCE` | `60` | Confidenza minima (0–100) di Tesseract per precompilare un campo dallo scontrino (RF_TRA_5) |
| `FORECAST_STRATEGY` | `percentile` | Algoritmo di stima delle spese variabili (RF_PRE_1, RNF_MA_2, Strategy Pattern) |
| `GEMINI_API_KEY` | vuota | Chiave di Google Gemini API per l'assistente (RF_PRE_5). Vuota: l'assistente risponde con il messaggio standard «non disponibile» e il resto del sistema funziona normalmente |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Modello usato dall'assistente |
| `GEMINI_THINKING_LEVEL` | `minimal` | Livello di ragionamento; basso per restare nei 5 secondi di RNF_PR_2 |
| `GEMINI_TIMEOUT_SECONDS` | `10` | Oltre questo tempo l'assistente risponde che il servizio non è disponibile (RNF_AF_4) |

**Generare una chiave JWT** (con Python installato, oppure con `uv run python` dalla cartella `backend`):

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

e copiarla in `JWT_SECRET_KEY`. Cambiando la chiave, gli utenti collegati devono rifare l'accesso.

**Abilitare l'assistente AI:**

1. creare una chiave in Google AI Studio (account Google, piano gratuito sufficiente per la demo);
2. inserirla in `backend/.env` come `GEMINI_API_KEY=<chiave>`;
3. ricreare il backend: `docker compose up -d --build backend`;
4. nell'applicazione, ogni utente deve attivare il **consenso** all'uso dell'assistente nel proprio profilo
   finanziario (RNF_PV_2): senza consenso l'assistente non invia nulla a Google. Verso Gemini sono inviati
   solo la domanda e valori aggregati (RNF_PV_1).

### 5.3 `frontend/.env.local` (solo sviluppo)

| Variabile | Default | Descrizione |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Indirizzo del backend visto dal browser. In Docker non si usa questo file: il valore è passato alla build da `docker-compose.yml` |

---

## 6. Dati dimostrativi

Il comando di seed (RNF_PK_1) crea quattro utenti costruiti sugli scenari del RAD, con saldo iniziale
riconciliato, transazioni, voci ricorrenti e movimenti pianificati datati rispetto al giorno in cui si esegue.

Con Docker il seed è automatico: il servizio `seed` lo esegue a ogni `docker compose up`, prima che parta il
backend. Per rilanciarlo a mano, a sistema avviato:

```bash
docker compose run --rm seed
```

Al primo avvio far eseguire subito un ciclo allo Scheduler, così gli alert e lo STS giornaliero dei nuovi
utenti sono pronti senza attendere la mezzanotte:

```bash
docker compose restart scheduler
```

| Utente | Email | Scenario del RAD | Cosa mostra |
|---|---|---|---|
| Chiara | `chiara.demo@safespend.test` | SC_RF_CG_3, SC_RF_CF_6 | Stipendio, assicurazione e acquisto ravvicinati: alert di rischio in dashboard |
| Marco | `marco.demo@safespend.test` | SC_RF_CF_4 | Saldo di 310 €: registrando una spesa di 45 € lo STS cala oltre il 30% e compare l'alert |
| Gilberto | `gilberto.demo@safespend.test` | SC_RF_PRE_2, SC_RF_PRE_3, SC_RF_CF_1 | Saldo di 1.500 € e affitto prima dello stipendio: simulare un portatile da 900 € dà «Critico» se immediato, «Sostenibile» se posticipato |
| Luca | `luca.demo@safespend.test` | SC_RF_CF_5 | Entrate irregolari: una tassa fra 75 giorni compare solo con l'orizzonte di 90 giorni |

La password di tutti gli utenti dimostrativi è `SafeSpend2026`. Sono account di prova: non vanno usati in
un'installazione reale.

Il seed è idempotente: un utente che esiste già viene saltato, quindi si può rilanciare senza duplicare né
cancellare dati.

---

## 7. Verifica dell'installazione

| # | Controllo | Comando o azione | Esito atteso |
|---|---|---|---|
| 1 | Stato dei servizi | `docker compose ps -a` | `db`, `backend`, `frontend` *healthy*; `scheduler` *running*; `db-init` e `seed` *exited (0)* |
| 2 | Backend | aprire http://localhost:8000/api/v1/health | `{"success":true, …, "data":{"status":"ok"}}` |
| 3 | Database | aprire http://localhost:8000/api/v1/health/db | risposta con `success: true` |
| 4 | API | aprire http://localhost:8000/docs | elenco delle operazioni, raggruppate per modulo |
| 5 | Frontend | aprire http://localhost:3000 | la pagina dell'applicazione si carica |
| 6 | Scheduler | `docker compose logs scheduler` | righe `Scheduler <data>: SchedulerReport(…failures=0)`, `Alert <data>: N utenti verificati, 0 errori` |
| 7 | Dati dimostrativi | accesso con `gilberto.demo@safespend.test` | dashboard con saldo, STS e livello di rischio |

---

## 8. Gestione del sistema installato

### 8.1 Comandi principali

| Operazione | Comando |
|---|---|
| Stato dei servizi | `docker compose ps` |
| Log di un servizio (in tempo reale) | `docker compose logs -f backend` (o `scheduler`, `frontend`, `db`) |
| Fermare senza cancellare nulla | `docker compose stop` |
| Riavviare | `docker compose start` |
| Rimuovere i container (i dati restano) | `docker compose down` |
| Ricostruire e riavviare un solo servizio | `docker compose up -d --build backend` |
| Avviare solo il database (per lo sviluppo) | `docker compose up -d db db-init` |

### 8.2 Persistenza dei dati

| Comando | Container | Dati del database |
|---|---|---|
| `docker compose stop` | fermati | conservati |
| `docker compose down` | rimossi | conservati e ricaricati al prossimo avvio |
| `docker compose up -d` | avviati | i dati esistenti sono caricati; `db-init` aggiunge solo ciò che manca |
| `docker compose down -v` | rimossi | **cancellati** (il volume viene eliminato) |

### 8.3 Aggiornare a una nuova versione

```bash
git pull
```

```bash
docker compose up -d --build
```

`db-init` riapplica lo schema senza toccare i dati esistenti; lo scheduler, ripartendo, recupera i giorni
eventualmente persi. Fare un backup prima di ogni aggiornamento (sezione 9.1).

---

## 9. Backup, ripristino e azzeramento dei dati

I backup sono file SQL salvati in `database/backups/` sul computer (cartella esclusa da git perché contiene
dati personali). Il servizio `db` deve essere avviato.

### 9.1 Backup

```bash
docker compose run --rm db-backup
```

Crea `database/backups/safespend_<data>_<ora>.sql`.

### 9.2 Ripristino

Sostituisce le tabelle attuali con quelle del backup:

```bash
docker compose run --rm -e BACKUP_FILE=safespend_20261204_103000.sql db-restore
```

I backup servono anche a spostare i dati da un computer a un altro.

### 9.3 Azzerare il database

1. (Consigliato) fare un backup: l'operazione non si può annullare.
2. Fermare il sistema e cancellare il volume:

   ```bash
   docker compose down -v
   ```

3. Riavviare: PostgreSQL crea un database vuoto e `db-init` applica lo schema.

   ```bash
   docker compose up -d --build
   ```

Se i container erano già stati rimossi e il volume è rimasto, cancellarlo per nome:

```bash
docker volume rm safespend_pgdata
```

---

## 10. Installazione per lo sviluppo

Per lavorare sul codice con il ricaricamento automatico: database in Docker, backend e frontend direttamente sul
computer.

### 10.1 Database

```bash
docker compose up -d db db-init
```

In alternativa, con un PostgreSQL 18 installato sul computer: `./database/start.sh` (macOS e Linux),
`.\database\start.ps1` (Windows) oppure, da `backend/`, `uv run python -m app.core.init_db`, che crea il
database se manca e applica lo schema. In questo caso impostare in `backend/.env` la porta del PostgreSQL locale
(di solito 5432) in `DATABASE_URL`.

### 10.2 Backend

```bash
cp backend/.env.example backend/.env
```

```bash
cd backend && uv sync
```

```bash
cd backend && uv run uvicorn app.main:app --reload
```

Le API rispondono su http://localhost:8000. Lo Scheduler è un processo separato: un ciclo (con il recupero dei
giorni persi) si esegue con

```bash
cd backend && uv run python -m app.service.scheduler.run
```

e con `--loop` resta attivo e ripete il ciclo ogni giorno alle 00:05. I dati dimostrativi si caricano con
`cd backend && uv run python -m app.core.seed`.

Per l'OCR fuori da Docker servono Tesseract 5 con la lingua italiana e Poppler:
`brew install tesseract tesseract-lang poppler` (macOS),
`sudo apt install tesseract-ocr tesseract-ocr-ita poppler-utils` (Linux); su Windows installare Tesseract
(con il pacchetto della lingua italiana) e Poppler e aggiungerli al `PATH`. Senza, l'OCR non funziona e i
relativi test vengono saltati.

### 10.3 Frontend

```bash
cp frontend/.env.example frontend/.env.local
```

```bash
cd frontend && npm install
```

```bash
cd frontend && npm run dev
```

L'applicazione risponde su http://localhost:3000.

### 10.4 Controlli prima di una pull request

Gli stessi della CI (dettagli in `CONTRIBUTING.md`):

```bash
cd backend && uv run ruff check . && uv run ruff format --check . && uv run pytest
```

```bash
cd frontend && npm run lint && npm run typecheck && npm run build
```

I test del backend usano il database su `localhost:5433` con lo schema applicato (sezione 10.1).

---

## 11. Disinstallazione

1. Fare un backup se i dati servono ancora (sezione 9.1).
2. Rimuovere container e dati:

   ```bash
   docker compose down -v
   ```

3. Rimuovere le immagini costruite:

   ```bash
   docker compose down --rmi local
   ```

4. Cancellare la cartella del repository.

---

## 12. Risoluzione dei problemi

| Problema | Causa | Soluzione |
|---|---|---|
| `docker: command not found` (macOS) | Docker Desktop installa il comando in `~/.docker/bin`, non sempre nel `PATH` | Avviare Docker Desktop e aggiungere `export PATH="$HOME/.docker/bin:$PATH"` a `~/.zshrc`, poi aprire un nuovo terminale |
| `Cannot connect to the Docker daemon` | Docker Desktop non è avviato | Avviarlo e attendere che sia pronto |
| `port is already allocated` | Una delle porte 3000, 8000 o 5433 è occupata | Cambiarla in `.env` (sezione 5.1) e rilanciare `docker compose up -d --build` |
| Errore su `env_file` / `required` | Docker Compose più vecchio della 2.24 | Aggiornare Docker Desktop o il plugin Compose |
| `db-init` termina con errore | Errore SQL nello schema o database non raggiungibile | `docker compose logs db-init` |
| `container … is unhealthy` (backend) | Il backend non si avvia (configurazione errata, database non raggiungibile) | `docker compose logs backend` |
| Lo scheduler si riavvia di continuo | Il primo ciclo fallisce (di solito il database non è pronto o lo schema non è aggiornato) | `docker compose logs scheduler`; poi `docker compose up -d` per riapplicare lo schema |
| Il frontend non raggiunge il backend (errori di rete o CORS) | Porte cambiate senza ricostruire il frontend | `docker compose up -d --build` |
| Accesso negato con i dati dimostrativi | Seed non eseguito (avvio con un comando diverso da `docker compose up`), oppure account bloccato dopo 5 tentativi errati (RF_AUT_2) | `docker compose logs seed`; rilanciarlo con `docker compose run --rm seed` (sezione 6); attendere la fine del blocco |
| L'assistente risponde sempre «non disponibile» | `GEMINI_API_KEY` vuota o non valida, consenso non attivo, Gemini oltre i 10 secondi | Sezione 5.2; `docker compose logs backend` |
| Nessun alert in dashboard dopo il seed | Lo Scheduler non ha ancora fatto un ciclo sui nuovi dati | `docker compose restart scheduler` |
| L'OCR non riconosce il testo (fuori da Docker) | Tesseract o la lingua italiana non installati | Sezione 10.2, oppure usare Docker |
| Una colonna nuova dello schema non compare | `CREATE TABLE IF NOT EXISTS` non modifica tabelle già esistenti | Lo schema contiene gli `ALTER TABLE` necessari; in sviluppo si può azzerare il database (sezione 9.3) |
| Dati spariti dopo un riavvio | È stato usato `docker compose down -v` | Ripristinare un backup (sezione 9.2) |

---

## 13. Limiti noti

- **HTTPS (RNF_SE_2).** L'installazione Docker espone i servizi in HTTP su `localhost`. Per un uso in rete va
  messo davanti un reverse proxy con certificato TLS (per esempio Nginx o Caddy); non è incluso nella consegna.
- **Chiave JWT di sviluppo.** Il default serve solo per la prova locale: in ogni altra installazione va
  impostata una chiave propria (sezione 5.2).
- **Account dimostrativi.** Hanno una password nota e vanno usati solo per la demo.
- **Assistente AI.** Dipende dalla disponibilità e dai limiti del piano gratuito di Google Gemini API; quando
  non risponde, il resto del sistema continua a funzionare (RNF_AF_4).
- **Una sola istanza.** Il sistema è dimensionato per un'unica istanza (RNF_SCA_1); lo scheduler non va avviato
  in più copie.
