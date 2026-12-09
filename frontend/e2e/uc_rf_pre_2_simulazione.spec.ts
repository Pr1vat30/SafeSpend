/*
 * UC_RF_PRE_2 - Simulare una spesa (RAD 1.2, autore AL; RF_PRE_2, RF_PRE_4, RNF_AF_1).
 *
 * Ogni test crea il proprio utente via API con saldo 1.000,00 € e Safety Buffer 300,00 €, senza
 * transazioni: la proiezione è piatta a 1.000,00 € e lo STS di partenza è 700,00 €. Con una spesa
 * oggi il Saldo Minimo è quindi 1000 − importo, e il livello di rischio dipende solo dall'importo:
 *   200 €  → Saldo Minimo 800 €  ≥ Buffer       → Sostenibile (flusso principale)
 *   800 €  → Saldo Minimo 200 €  < Buffer, ≥ 0  → Attenzione  (flusso alternativo 7.a)
 *   1200 € → Saldo Minimo −200 € < 0            → Critico     (flusso alternativo 7.a)
 * I passi del caso d'uso si eseguono dalla UI; le verifiche sui dati salvati (RNF_AF_1) via API.
 */

import {
  expect,
  test,
  type APIRequestContext,
  type Page,
} from "@playwright/test";

import { API_URL, authHeader, createUser } from "./helpers";

const BALANCE = "1000.00";
const BUFFER = "300.00";

/** Data di oggi a Roma (yyyy-mm-dd), lo stesso "oggi" del backend. */
function romeDate(daysFromToday = 0): string {
  const today = new Intl.DateTimeFormat("sv-SE", {
    timeZone: "Europe/Rome",
  }).format(new Date());
  const day = new Date(today + "T12:00:00Z");
  day.setUTCDate(day.getUTCDate() + daysFromToday);
  return day.toISOString().slice(0, 10);
}

/** Passi 1-2: l'utente apre la simulazione e vede saldo, STS e Safety Buffer correnti. */
async function openSimulation(page: Page, token: string) {
  await page.addInitScript(
    (value) => localStorage.setItem("safespend_token", value),
    token,
  );
  await page.goto("/simulation");
  await expect(
    page.getByRole("heading", { name: "Simula una spesa" }),
  ).toBeVisible();
}

/** Passo 3: importo, data e categoria; la simulazione parte con "Simula". */
async function fillExpense(page: Page, amount: string, date = romeDate()) {
  await page.getByLabel("Importo (€)").fill(amount);
  await page.getByLabel("Data della spesa").fill(date);
  await page.getByLabel("Categoria").selectOption({ label: "Trasporti" });
}

/** Valore mostrato accanto a un'etichetta dell'esito (Saldo Minimo, Data Critica, ...). */
function outcome(page: Page, label: string) {
  return page
    .getByRole("region", { name: /^Spesa di/ })
    .locator("dl > div")
    .filter({ has: page.getByText(label, { exact: true }) })
    .getByRole("definition");
}

/** Stato salvato dell'utente: saldo e STS del contesto e numero di transazioni. */
async function savedState(request: APIRequestContext, token: string) {
  const headers = authHeader(token);
  const context = await request.get(`${API_URL}/simulation`, { headers });
  const transactions = await request.get(`${API_URL}/transactions`, {
    headers,
  });
  expect(context.ok(), await context.text()).toBeTruthy();
  expect(transactions.ok(), await transactions.text()).toBeTruthy();
  const ctx = (await context.json()).data;
  const list = (await transactions.json()).data;
  return {
    balance: ctx.reconciled_balance,
    sts: ctx.safe_to_spend,
    transactions: Array.isArray(list)
      ? list.length
      : (list.items?.length ?? list.total),
  };
}

test.describe("UC_RF_PRE_2 - Simulare una spesa", () => {
  test("TC_4.1 flusso principale: spesa sostenibile, esito mostrato e nessun dato salvato", async ({
    page,
    request,
  }) => {
    const user = await createUser(request, {
      currentBalance: BALANCE,
      safetyBuffer: BUFFER,
    });
    const before = await savedState(request, user.token);

    // Passi 1-2: modulo con la situazione attuale
    await openSimulation(page, user.token);
    const situation = page.getByLabel("Situazione attuale");
    await expect(situation).toContainText("1000,00 €");
    await expect(situation).toContainText("700,00 €");
    await expect(situation).toContainText("300,00 €");

    // Passi 3-7: spesa di 200 € oggi
    await fillExpense(page, "200");
    await page.getByRole("button", { name: "Simula" }).click();

    const result = page.getByRole("region", { name: /^Spesa di 200,00 €/ });
    await expect(result).toBeVisible();
    await expect(
      result.getByText("Sostenibile", { exact: true }),
    ).toBeVisible();
    await expect(result.getByRole("status")).toContainText(
      "Il saldo resta sopra il Safety Buffer per tutto l'orizzonte.",
    );
    await expect(outcome(page, "Saldo Minimo")).toHaveText("800,00 €");
    await expect(outcome(page, "Safe-to-Spend residuo")).toHaveText("500,00 €");
    await expect(result).toContainText("prima 700,00 €");
    await expect(
      result.getByText("Senza la spesa", { exact: true }),
    ).toBeVisible();
    await expect(
      result.getByText("Con la spesa", { exact: true }),
    ).toBeVisible();

    // RNF_AF_1: la simulazione non ha salvato niente
    expect(await savedState(request, user.token)).toEqual(before);

    // Passi 8-9: chiusura, lo scenario viene scartato
    await page.getByRole("button", { name: "Chiudi simulazione" }).click();
    await expect(result).toHaveCount(0);
    expect(await savedState(request, user.token)).toEqual(before);
  });

  test("TC_4.2 flusso alternativo 7.a: esito Attenzione, Data Critica e confronto in risalto", async ({
    page,
    request,
  }) => {
    const user = await createUser(request, {
      currentBalance: BALANCE,
      safetyBuffer: BUFFER,
    });
    await openSimulation(page, user.token);

    await fillExpense(page, "800");
    await page.getByRole("button", { name: "Simula" }).click();

    const result = page.getByRole("region", { name: /^Spesa di 800,00 €/ });
    await expect(result.getByText("Attenzione", { exact: true })).toBeVisible();
    await expect(result.getByRole("status")).toContainText(
      "Il saldo scende sotto il Safety Buffer, ma resta positivo.",
    );
    await expect(result.getByRole("status")).toContainText(
      "Senza la spesa il livello sarebbe Sostenibile.",
    );
    await expect(outcome(page, "Saldo Minimo")).toHaveText("200,00 €");
    await expect(outcome(page, "Safe-to-Spend residuo")).toHaveText("0,00 €");
    // 7.a1: la Data Critica è indicata sul grafico; 7.a2: "Confronta alternative" in risalto
    await expect(result).toContainText("con la spesa è il");
    await expect(
      result.getByText(
        "Pagare più avanti o a rate potrebbe tenerti sopra il Safety Buffer.",
      ),
    ).toBeVisible();

    // Passo 8: dall'esito si passa al confronto delle alternative (UC_RF_PRE_3)
    await result.getByRole("button", { name: "Confronta alternative" }).click();
    await expect(
      page.getByRole("heading", { name: "Confronta alternative" }),
    ).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Confronta scenari" }),
    ).toBeVisible();
  });

  test("TC_4.3 flusso alternativo 7.a: esito Critico con saldo negativo", async ({
    page,
    request,
  }) => {
    const user = await createUser(request, {
      currentBalance: BALANCE,
      safetyBuffer: BUFFER,
    });
    await openSimulation(page, user.token);

    await fillExpense(page, "1200");
    await page.getByRole("button", { name: "Simula" }).click();

    const result = page.getByRole("region", { name: /^Spesa di 1200,00 €/ });
    await expect(result.getByText("Critico", { exact: true })).toBeVisible();
    await expect(result.getByRole("status")).toContainText(
      "Il saldo diventa negativo",
    );
    await expect(outcome(page, "Saldo Minimo")).toHaveText("-200,00 €");
    await expect(
      result.getByRole("button", { name: "Confronta alternative" }),
    ).toBeVisible();
  });

  test("TC_4.4 errore 4.a: importo zero o non numerico, simulazione bloccata", async ({
    page,
    request,
  }) => {
    const user = await createUser(request, {
      currentBalance: BALANCE,
      safetyBuffer: BUFFER,
    });
    await openSimulation(page, user.token);
    const amount = page.getByLabel("Importo (€)");
    const simulate = page.getByRole("button", { name: "Simula" });

    await fillExpense(page, "0");
    await amount.blur();
    await expect(
      page.getByText("Inserire un importo maggiore di zero"),
    ).toBeVisible();
    await expect(amount).toHaveAttribute("aria-invalid", "true");
    await expect(simulate).toBeDisabled();

    await amount.fill("abc");
    await expect(
      page.getByText("Inserire un importo maggiore di zero"),
    ).toBeVisible();
    await expect(simulate).toBeDisabled();

    // Si riprende dal passo 3: con un importo valido la simulazione parte
    await amount.fill("50");
    await expect(
      page.getByText("Inserire un importo maggiore di zero"),
    ).toHaveCount(0);
    await simulate.click();
    await expect(
      page.getByRole("region", { name: /^Spesa di 50,00 €/ }),
    ).toBeVisible();
  });

  test("TC_4.5 errore 4.b: data oltre la fine dell'orizzonte, simulazione bloccata", async ({
    page,
    request,
  }) => {
    const user = await createUser(request, {
      currentBalance: BALANCE,
      safetyBuffer: BUFFER,
    });
    await openSimulation(page, user.token);
    const date = page.getByLabel("Data della spesa");

    await fillExpense(page, "100", romeDate(120)); // orizzonte di 30 giorni
    await date.blur();
    await expect(
      page.getByText(
        "La data deve essere compresa tra oggi e la fine dell'orizzonte",
      ),
    ).toBeVisible();
    await expect(page.getByRole("button", { name: "Simula" })).toBeDisabled();

    // Anche il backend rifiuta la data (validazione ripetuta lato server)
    const categories = await request.get(`${API_URL}/categories`, {
      headers: authHeader(user.token),
    });
    const transport = (await categories.json()).data.find(
      (c: { name: string; type: string }) =>
        c.name === "Trasporti" && c.type === "expense",
    );
    const response = await request.post(`${API_URL}/simulation/what-if`, {
      headers: authHeader(user.token),
      data: {
        amount: "100.00",
        expense_date: romeDate(120),
        id_category: transport.id_category,
      },
    });
    expect(response.ok()).toBeFalsy();
    expect((await response.json()).success).toBe(false);
  });
});
