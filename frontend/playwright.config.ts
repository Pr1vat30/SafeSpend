import { defineConfig, devices } from "@playwright/test";

/**
 * Test end-to-end di SafeSpend (RNF_OP_1, task 4.5 della WBS).
 *
 * I test vanno in `e2e/`, un file per caso d'uso: vedi `e2e/README.md` e il modello `e2e/_template.ts`.
 * L'applicazione deve essere già avviata (`docker compose up -d --build --wait`): Playwright non la
 * avvia. In CI il job `e2e` la avvia con Docker Compose e passa BASE_URL; in locale valgono i default.
 *
 *   npx playwright test                       tutti i test
 *   npx playwright test e2e/uc_rf_pre_2*      un solo caso d'uso
 *   npx playwright test --ui                  modalità interattiva
 *   npx playwright show-report                report dell'ultima esecuzione
 */

// Indirizzo del frontend: stesso default di docker-compose.yml (quello dell'API è in e2e/helpers.ts)
const BASE_URL = process.env.BASE_URL ?? "http://localhost:3000";

export default defineConfig({
  testDir: "./e2e",
  // I file _template.ts e helpers.ts non sono test: vengono presi solo i *.spec.ts
  testMatch: "**/*.spec.ts",

  // Ogni test crea il proprio utente (e2e/helpers.ts), quindi i file possono girare in parallelo
  fullyParallel: true,
  // In CI un test.only dimenticato fa fallire la suite invece di saltare gli altri test
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: process.env.CI ? 2 : undefined,
  timeout: 30_000,
  expect: { timeout: 5_000 },

  // In CI il report HTML viene caricato come artifact `playwright-report` quando un test fallisce
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : [["list"], ["html"]],

  use: {
    baseURL: BASE_URL,
    locale: "it-IT",
    timezoneId: "Europe/Rome",
    // Traccia, screenshot e video solo dei test falliti, per il Test Incident Report
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "retain-on-failure",
  },

  // La CI installa solo Chromium (`npx playwright install --with-deps chromium`)
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
