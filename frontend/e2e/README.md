# Test end-to-end (Playwright)

Test dei flussi principali dei 6 casi d'uso (RNF_OP_1), eseguiti dal browser sull'applicazione avviata con
Docker Compose. Configurazione in [`../playwright.config.ts`](../playwright.config.ts).

## Dove caricarli

I test si caricano sul branch **`chore/tm-testing`**, insieme ai test di unità Category Partition del
backend (`backend/tests/category_partition/`). Dal branch i PM apriranno la PR verso `main`.

```bash
git fetch origin
git switch chore/tm-testing
git pull                         # prima di iniziare, per avere i test degli altri
# ... scrivi e prova i test ...
git add frontend/e2e/uc_rf_...spec.ts
git commit -m "test(e2e): UC_RF_PRE_2 flusso principale e importo non valido"
git push
```

Se `git pull` rifiuta l'aggiornamento perché il branch è stato rifatto il 05/12:
`git reset --hard origin/chore/tm-testing` (prima salva altrove eventuali file non ancora committati).

## Un file per caso d'uso

Parti da [`_template.ts`](_template.ts) e copialo con il nome della tabella. Solo i file `*.spec.ts` vengono
eseguiti.

| File | Caso d'uso | Autori nel RAD |
|---|---|---|
| `uc_rf_cf_1_dashboard.spec.ts` | UC_RF_CF_1 – Consultare la Proiezione del Saldo e lo STS | AV, LT |
| `uc_rf_cf_2_ricorrenti.spec.ts` | UC_RF_CF_2 – Gestire una Voce Ricorrente | LC, FF |
| `uc_rf_cg_3_alert.spec.ts` | UC_RF_CG_3 – Ricevere e Gestire un Alert di Rischio | LC, FF |
| `uc_rf_pre_2_simulazione.spec.ts` | UC_RF_PRE_2 – Simulare una spesa | DS, AL |
| `uc_rf_pre_3_alternative.spec.ts` | UC_RF_PRE_3 – Confrontare Alternative di Acquisto | AV |
| `uc_rf_pre_5_assistente.spec.ts` | UC_RF_PRE_5 – Consultare l'Assistente Conversazionale | DS |

Nel titolo di ogni `test` metti l'identificativo del test case della TCS nel formato `TC_<n>.<m>` del Requirements Management Plan (es. `TC_3.1`): così il report di
Playwright si collega direttamente a TCS, TIR e TSR.

## Regole

- **Dati:** in CI il database è vuoto. Ogni test crea il proprio utente con `createUser` ([`helpers.ts`](helpers.ts))
  e prepara le precondizioni via API; la UI si usa per i passi del caso d'uso. Non usare gli utenti demo del seed.
- **Selettori:** `getByRole`, `getByLabel`, `getByText`. Evita classi CSS e percorsi XPath.
- **Attese:** usa `expect(...)` (riprova da solo), mai `page.waitForTimeout`.
- **Assistente (UC_RF_PRE_5):** in CI non c'è la chiave Gemini; verifica il messaggio di assistente non
  disponibile, oppure segna il test con `test.skip(!process.env.GEMINI_API_KEY, "...")`.
- Non cancellare `smoke.spec.ts`: senza almeno un test il job `e2e` della CI fallisce.

## Eseguirli in locale

```bash
docker compose up -d --build --wait     # dalla radice del repository
cd frontend
npm ci
npx playwright install chromium         # solo la prima volta
npx playwright test                     # tutti
npx playwright test e2e/uc_rf_pre_2*    # un caso d'uso
npx playwright test --ui                # interattivo, utile per scrivere i selettori
npx playwright codegen localhost:3000   # registra i click e genera il codice
npx playwright show-report              # report HTML, con trace e screenshot dei test falliti
```

Report, trace e screenshot dei test falliti servono per il Test Incident Report (TIR).
