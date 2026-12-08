/*
 * UC_RF_PRE_3 - Alternative Simulator.
 *
 * Questi tre test verificano il frontend Playwright isolando le API con route.fulfill:
 * - caricamento del modulo;
 * - validazione client-side dell'importo;
 * - visualizzazione dei tre scenari e assenza di persistenza durante il confronto.
 *
 * NOTA: sono test E2E del flusso browser con API simulate, non verificano il backend reale.
 * Questo isolamento evita che un backend locale non aggiornato (404 su /categories o
 * /simulation) o un problema di registrazione/login renda impossibile testare la UI.
 */

import { expect, test, type Page, type Route } from "@playwright/test";

const API = "**/api/v1";

function isoDate(daysFromToday = 0): string {
  const date = new Date();
  date.setHours(12, 0, 0, 0);
  date.setDate(date.getDate() + daysFromToday);
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

const context = {
  reconciled_balance: "1500.00",
  reconciliation_date: isoDate(),
  safety_buffer: "200.00",
  safe_to_spend: "1300.00",
  risk_level: "Sostenibile",
  horizon_start: isoDate(),
  horizon_end: isoDate(90),
  disclaimer: "Simulazione a scopo informativo; non costituisce consulenza finanziaria.",
};

const categories = [
  {
    id_category: 1,
    name: "Trasporti",
    type: "expense",
    is_default: true,
    created_at: `${isoDate()}T00:00:00`,
  },
];

function projection(safeToSpend: string, minimumBalance: string) {
  return {
    daily_balances: [
      { date: isoDate(), balance: minimumBalance },
      { date: isoDate(1), balance: minimumBalance },
    ],
    minimum_balance: minimumBalance,
    critical_date: isoDate(),
    safe_to_spend: safeToSpend,
    daily_safe_to_spend: "14.44",
    risk_level: "Sostenibile",
    variable_expense_estimate_missing: false,
  };
}

const alternatives = {
  expense: {
    amount: "900.00",
    expense_date: isoDate(),
    id_category: 1,
    postponed_date: null,
    postpone_to_next_income: true,
    installments: 3,
    taeg: "0",
  },
  options: [
    {
      mode: "immediate",
      payment_date: isoDate(),
      installments: null,
      installment_amount: null,
      taeg: null,
      total_cost: "900.00",
      minimum_balance: "400.00",
      critical_date: isoDate(),
      risk_level: "Sostenibile",
      active_installments_in_month: "0.00",
      projection: projection("400.00", "400.00"),
    },
    {
      mode: "postponed",
      payment_date: isoDate(17),
      installments: null,
      installment_amount: null,
      taeg: null,
      total_cost: "900.00",
      minimum_balance: "950.00",
      critical_date: isoDate(17),
      risk_level: "Sostenibile",
      active_installments_in_month: "0.00",
      projection: projection("950.00", "950.00"),
    },
    {
      mode: "installments",
      payment_date: isoDate(),
      installments: 3,
      installment_amount: "300.00",
      taeg: "0.00",
      total_cost: "900.00",
      minimum_balance: "1000.00",
      critical_date: isoDate(),
      risk_level: "Sostenibile",
      active_installments_in_month: "0.00",
      projection: projection("1000.00", "1000.00"),
    },
  ],
  best_mode: "installments",
  disclaimer: "Simulazione a scopo informativo; non costituisce consulenza finanziaria.",
};

async function mockSimulatorApi(page: Page): Promise<{ compareCalls: () => number; applyCalls: () => number }> {
  let comparisons = 0;
  let applications = 0;

  await page.addInitScript(() => {
    window.localStorage.setItem("safespend_token", "playwright-mocked-token");
  });

  await page.route(`${API}/simulation`, async (route: Route) => {
    if (route.request().method() === "GET") {
      await route.fulfill({ status: 200, json: { success: true, message: null, error: null, data: context } });
      return;
    }
    await route.continue();
  });

  await page.route(`${API}/categories`, async (route: Route) => {
    if (route.request().method() === "GET") {
      await route.fulfill({ status: 200, json: { success: true, message: null, error: null, data: categories } });
      return;
    }
    await route.continue();
  });

  await page.route(`${API}/simulation/alternatives`, async (route: Route) => {
    if (route.request().method() === "POST") {
      comparisons += 1;
      await route.fulfill({
        status: 200,
        json: { success: true, message: "Confronto completato", error: null, data: alternatives },
      });
      return;
    }
    await route.continue();
  });

  await page.route(`${API}/simulation/alternatives/apply`, async (route: Route) => {
    if (route.request().method() === "POST") {
      applications += 1;
      await route.fulfill({
        status: 201,
        json: {
          success: true,
          message: "Scenario applicato",
          error: null,
          data: {
            mode: "immediate",
            id_planned_transaction: 1,
            id_recurring_rule: null,
            payment_date: isoDate(),
            amount: "900.00",
          },
        },
      });
      return;
    }
    await route.continue();
  });

  return {
    compareCalls: () => comparisons,
    applyCalls: () => applications,
  };
}

async function openSimulator(page: Page): Promise<void> {
  await page.goto("/simulation");
  await page.waitForLoadState("domcontentloaded");

  console.log("URL effettivo:", page.url());
  console.log("Titolo documento:", await page.title());

  console.log(
    "Contenuto pagina:",
    (await page.locator("body").innerText()).slice(0, 3000),
  );

  await page.screenshot({
    path: "simulation-debug.png",
    fullPage: true,
  });
}

test.describe("UC_RF_PRE_3 - Confrontare Alternative di Acquisto", () => {
  test("TC_4.2.1 - Il simulatore carica contesto finanziario e categorie", async ({ page }) => {
    await mockSimulatorApi(page);
    await openSimulator(page);

    await expect(page.getByText("Saldo riconciliato", { exact: false })).toBeVisible();
    await expect(page.getByLabel("Importo (€)")).toBeVisible();
    await expect(page.getByLabel("Categoria")).toBeVisible();
    await expect(page.getByLabel("Categoria").getByRole("option", { name: "Trasporti" })).toBeAttached();
  });

  test("TC_4.2.2 - Un importo pari a zero viene bloccato senza chiamare il confronto", async ({ page }) => {
    const api = await mockSimulatorApi(page);
    await openSimulator(page);

    await page.getByLabel("Importo (€)").fill("0");
    await page.getByRole("button", { name: "Confronta scenari" }).click();

    await expect(page.getByRole("alert")).toContainText(
      "Inserisci un importo maggiore di zero, con al massimo due decimali",
    );
    expect(api.compareCalls()).toBe(0);
    expect(api.applyCalls()).toBe(0);
    await expect(page.getByRole("heading", { name: "Pagamento Immediato (Cash)" })).toHaveCount(0);
  });

  test("TC_4.2.3 - Il confronto mostra i tre scenari senza applicarne nessuno", async ({ page }) => {
    const api = await mockSimulatorApi(page);
    await openSimulator(page);

    await page.getByLabel("Importo (€)").fill("900");
    await page.getByLabel("Categoria").selectOption("1");
    await page.getByRole("button", { name: "Confronta scenari" }).click();

    await expect(page.getByRole("heading", { name: "Pagamento Immediato (Cash)" })).toBeVisible();
    await expect(page.getByRole("heading", { name: /Posticipo al prossimo incasso/ })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Rateizzazione 3x a Tasso Zero" })).toBeVisible();
    await expect(page.getByRole("region", { name: "Scenari a confronto" })).toBeVisible();

    expect(api.compareCalls()).toBe(1);
    expect(api.applyCalls()).toBe(0);
  });
});
