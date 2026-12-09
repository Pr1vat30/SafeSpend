/*
 * UC_RF_PRE_3 - Confrontare Alternative di Acquisto (RF_PRE_3, RNF_AF_1).
 *
 * Ogni test crea il proprio utente via API con saldo 1.000,00 € e Safety Buffer 300,00 €, senza
 * transazioni. Dalla pagina Simulazione l'utente simula una spesa di 800 € (esito Attenzione) e
 * apre "Confronta alternative", che riprende la stessa spesa. Le verifiche sui dati salvati
 * (RNF_AF_1: nessun salvataggio finché non si applica uno scenario) si fanno via API.
 */

import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

import { API_URL, authHeader, createUser } from "./helpers";

const BALANCE = "1000.00";
const BUFFER = "300.00";

/** Data di oggi a Roma (yyyy-mm-dd), lo stesso "oggi" del backend. */
function romeDate(daysFromToday = 0): string {
  const today = new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Rome" }).format(new Date());
  const day = new Date(today + "T12:00:00Z");
  day.setUTCDate(day.getUTCDate() + daysFromToday);
  return day.toISOString().slice(0, 10);
}

/** Saldo, STS, transazioni e movimenti pianificati salvati per l'utente. */
async function savedState(request: APIRequestContext, token: string) {
  const headers = authHeader(token);
  const responses = await Promise.all(
    ["/simulation", "/transactions", "/planned-transactions"].map((path) =>
      request.get(`${API_URL}${path}`, { headers }),
    ),
  );
  for (const response of responses) expect(response.ok(), await response.text()).toBeTruthy();
  const [ctx, transactions, planned] = await Promise.all(responses.map(async (r) => (await r.json()).data));
  const count = (list: { items?: unknown[]; total?: number } | unknown[]) =>
    Array.isArray(list) ? list.length : (list.items?.length ?? list.total);
  return {
    balance: ctx.reconciled_balance,
    sts: ctx.safe_to_spend,
    transactions: count(transactions),
    planned: count(planned),
  };
}

/** Passi 1-2: simulazione di 800 € oggi e apertura del confronto; restituisce il modulo. */
async function openComparison(page: Page, token: string) {
  await page.addInitScript((value) => localStorage.setItem("safespend_token", value), token);
  await page.goto("/simulation");
  await expect(page.getByRole("heading", { name: "Simula una spesa" })).toBeVisible();

  await page.getByLabel("Importo (€)").fill("800");
  await page.getByLabel("Data della spesa").fill(romeDate());
  await page.getByLabel("Categoria").selectOption({ label: "Trasporti" });
  await page.getByRole("button", { name: "Simula" }).click();
  await expect(page.getByRole("region", { name: /^Spesa di 800,00 €/ })).toBeVisible();

  await page.getByRole("button", { name: "Confronta alternative" }).click();
  const form = page.locator("form").filter({ has: page.getByRole("heading", { name: "Confronta alternative" }) });
  await expect(form).toBeVisible();
  return form;
}

test.describe("UC_RF_PRE_3 - Confrontare Alternative di Acquisto", () => {
  test("TC_4.2.1 - Il confronto riprende la spesa simulata, la situazione e le categorie", async ({
    page,
    request,
  }) => {
    const user = await createUser(request, { currentBalance: BALANCE, safetyBuffer: BUFFER });
    const form = await openComparison(page, user.token);

    const situation = page.getByLabel("Situazione attuale");
    await expect(situation).toContainText("1000,00 €");
    await expect(situation).toContainText("300,00 €");

    await expect(form.getByLabel("Importo (€)")).toHaveValue(/^800/);
    await expect(form.getByLabel("Data della spesa")).toHaveValue(romeDate());
    await expect(form.getByLabel("Categoria").getByRole("option", { name: "Trasporti" })).toBeAttached();
    await expect(form.getByRole("button", { name: "Confronta scenari" })).toBeEnabled();
  });

  test("TC_4.2.2 - Un importo pari a zero viene bloccato senza calcolare né salvare scenari", async ({
    page,
    request,
  }) => {
    const user = await createUser(request, { currentBalance: BALANCE, safetyBuffer: BUFFER });
    const before = await savedState(request, user.token);
    const form = await openComparison(page, user.token);

    await form.getByLabel("Importo (€)").fill("0");
    await form.getByRole("button", { name: "Confronta scenari" }).click();

    await expect(form.getByRole("alert")).toContainText(
      "Inserisci un importo maggiore di zero, con al massimo due decimali",
    );
    await expect(page.getByRole("region", { name: "Scenari a confronto" })).toHaveCount(0);
    expect(await savedState(request, user.token)).toEqual(before);
  });

  test("TC_4.2.3 - Il confronto mostra i tre scenari senza applicarne nessuno", async ({
    page,
    request,
  }) => {
    const user = await createUser(request, { currentBalance: BALANCE, safetyBuffer: BUFFER });
    const before = await savedState(request, user.token);
    const form = await openComparison(page, user.token);

    // Posticipo a una data fissa (l'utente non ha incassi), 3 rate a TAEG 0 (valori predefiniti)
    await form.getByText("A una data", { exact: true }).click();
    await form.getByLabel("Data di posticipo").fill(romeDate(10));
    await form.getByRole("button", { name: "Confronta scenari" }).click();

    const scenarios = page.getByRole("region", { name: "Scenari a confronto" });
    await expect(scenarios).toBeVisible();
    await expect(scenarios.getByRole("heading", { name: "Pagamento Immediato (Cash)" })).toBeVisible();
    await expect(scenarios.getByRole("heading", { name: /^Posticipo al/ })).toBeVisible();
    await expect(scenarios.getByRole("heading", { name: "Rateizzazione 3x a Tasso Zero" })).toBeVisible();

    // RNF_AF_1: il confronto non salva niente finché non si applica uno scenario
    expect(await savedState(request, user.token)).toEqual(before);
  });
});
