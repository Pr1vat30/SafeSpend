/*
 * UC_RF_CG_3 - Ricevere e Gestire un Alert di Rischio (LC, FF).
 *
 * Flussi coperti (test case della TCS, gruppi TC_6.1 e TC_6.2):
 *   - TC_6.1 flusso principale: una voce ricorrente porta il saldo sotto il Safety Buffer, il sistema
 *     crea l'alert di rischio, l'utente lo apre, l'alert diventa "letto" e compaiono le azioni successive;
 *   - TC_6.2 condizione (b): la stessa voce scade oggi e supera lo STS giornaliero, quindi compare
 *     anche l'alert di uscita in scadenza;
 *   - TC_6.1 nessuna condizione vera: con una voce sostenibile non c'è nessun alert.
 *
 * Precondizioni preparate via API: utente con saldo 1.500,00 € e Safety Buffer 200,00 € e una voce
 * ricorrente creata con POST /recurring-rules. L'endpoint avvia la verifica degli alert in background
 * (refresh_user_alerts, dopo la risposta), quindi il test attende con expect.poll che l'alert esista.
 * Il token JWT è messo in localStorage ("safespend_token"), come in uc_rf_cf_2_ricorrenti.spec.ts.
 */

import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

import { API_URL, authHeader, createUser, type TestUser } from "./helpers";

interface AlertRead {
  id_alert: number;
  type: "risk_level" | "impending_expense" | "sts_drop";
  message: string;
  status: "active" | "read" | "resolved";
}

/** Data odierna nel fuso Europe/Rome (yyyy-mm-dd), lo stesso usato dal backend. */
function todayRome(): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Rome" }).format(new Date());
}

/** Crea via API una voce ricorrente mensile di uscita che parte oggi, nella categoria indicata. */
async function createExpenseRule(
  request: APIRequestContext,
  user: TestUser,
  rule: { name: string; amount: string; category: string },
): Promise<void> {
  const categories = await request.get(`${API_URL}/categories`, { headers: authHeader(user.token) });
  expect(categories.ok(), await categories.text()).toBeTruthy();
  const category = ((await categories.json()).data as { id_category: number; name: string }[]).find(
    (c) => c.name === rule.category,
  );
  expect(category, `categoria ${rule.category} non trovata`).toBeDefined();

  const created = await request.post(`${API_URL}/recurring-rules`, {
    headers: authHeader(user.token),
    data: {
      name: rule.name,
      type: "expense",
      amount: rule.amount,
      id_category: category!.id_category,
      frequency: "monthly",
      first_occurrence_date: todayRome(),
      end_date: null,
    },
  });
  expect(created.status(), await created.text()).toBe(201);
}

async function listAlerts(request: APIRequestContext, user: TestUser): Promise<AlertRead[]> {
  const response = await request.get(`${API_URL}/alerts`, { headers: authHeader(user.token) });
  expect(response.ok(), await response.text()).toBeTruthy();
  return (await response.json()).data;
}

/** Attende che la verifica in background abbia creato un alert del tipo indicato. */
async function waitForAlert(request: APIRequestContext, user: TestUser, type: AlertRead["type"]): Promise<void> {
  await expect
    .poll(async () => (await listAlerts(request, user)).map((a) => a.type), { timeout: 15_000 })
    .toContain(type);
}

async function openAlertsPage(page: Page, user: TestUser): Promise<void> {
  await page.addInitScript((token) => window.localStorage.setItem("safespend_token", token), user.token);
  await page.goto("/alerts");
  await expect(page.getByRole("heading", { name: "Alert" })).toBeVisible();
}

test.describe("UC_RF_CG_3 - Ricevere e Gestire un Alert di Rischio", () => {
  test("TC_6.1 flusso principale: alert di rischio mostrato, aperto e segnato come letto", async ({ page, request }) => {
    // Saldo 1.500 € e Safety Buffer 200 €: un affitto di 1.400 € da oggi porta il saldo a 100 €
    const user = await createUser(request, { currentBalance: "1500.00", safetyBuffer: "200.00" });
    await createExpenseRule(request, user, { name: "Affitto", amount: "1400.00", category: "Casa" });
    await waitForAlert(request, user, "risk_level");

    // Passi 4-5: l'utente apre gli alert e vede causa e importi
    await openAlertsPage(page, user);
    const alerts = page.getByRole("region", { name: "Alert" });
    const risk = alerts.getByRole("listitem").filter({ hasText: "Livello di rischio" });
    await expect(risk).toBeVisible();
    await expect(risk).toContainText("Affitto");
    await expect(risk).toContainText("sotto il tuo Safety Buffer di 200 €");
    await expect(risk).not.toContainText("letto");

    // Passi 6-7: selezionando l'alert, questo diventa "letto" e compaiono le azioni successive
    await risk.getByRole("button", { name: "Apri" }).click();
    await expect(risk.getByRole("button", { name: "Aperto" })).toBeVisible();
    await expect(risk).toContainText("· letto");
    await expect(risk.getByRole("link", { name: "Simula una spesa" })).toBeVisible();
    await expect(risk.getByRole("link", { name: "Confronta alternative" })).toBeVisible();

    // Exit condition: lo stato è salvato nel database
    const saved = (await listAlerts(request, user)).find((a) => a.type === "risk_level");
    expect(saved?.status).toBe("read");
  });

  test("TC_6.2 condizione (b): uscita in scadenza che supera lo STS giornaliero", async ({ page, request }) => {
    const user = await createUser(request, { currentBalance: "1500.00", safetyBuffer: "200.00" });
    await createExpenseRule(request, user, { name: "Affitto", amount: "1400.00", category: "Casa" });
    await waitForAlert(request, user, "impending_expense");

    await openAlertsPage(page, user);
    const impending = page
      .getByRole("region", { name: "Alert" })
      .getByRole("listitem")
      .filter({ hasText: "Uscita in scadenza" });
    await expect(impending).toBeVisible();
    await expect(impending).toContainText("«Affitto» di 1.400 €");
    await expect(impending).toContainText("supera il tuo STS giornaliero");
  });

  test("TC_6.1 nessuna condizione vera: con una voce sostenibile non compare nessun alert", async ({ page, request }) => {
    const user = await createUser(request, { currentBalance: "1500.00", safetyBuffer: "200.00" });
    await createExpenseRule(request, user, { name: "Abbonamento musica", amount: "10.00", category: "Svago" });

    await openAlertsPage(page, user);
    await expect(page.getByText("Nessun alert: la tua proiezione è in ordine.")).toBeVisible();
    expect(await listAlerts(request, user)).toHaveLength(0);
  });
});
