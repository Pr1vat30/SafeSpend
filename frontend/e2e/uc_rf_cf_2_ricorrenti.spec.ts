/*
 * UC_RF_CF_2 - Gestire una Voce Ricorrente (LC, FF).
 *
 * Flussi coperti (test case della TCS, gruppi TC_5.1 e TC_5.2):
 *   - TC_5.1 flusso principale: voce sostenibile, anteprima dell'impatto e salvataggio;
 *   - TC_5.1 eccezione 4.a2: dati non validi, errori accanto ai campi e nessun salvataggio;
 *   - TC_5.2 flusso alternativo 5.a2: voce che porta il saldo sotto il Safety Buffer, avviso,
 *     ritorno al modulo con i dati già inseriti e nessun salvataggio.
 *
 * Precondizioni preparate via API (createUser): utente con saldo 1.500,00 € e Safety Buffer 200,00 €.
 * Il frontend legge il token JWT da localStorage ("safespend_token"), quindi lo impostiamo prima di
 * aprire la pagina: finché la pagina di login non è in main (TODO FE-01 in helpers.ts) è il modo più
 * semplice per entrare come l'utente di test.
 */

import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

import { API_URL, authHeader, createUser, type TestUser } from "./helpers";

/** Apre /recurring-rules come l'utente indicato e attende che la lista sia caricata. */
async function openRecurringRules(page: Page, user: TestUser): Promise<void> {
  await page.addInitScript((token) => window.localStorage.setItem("safespend_token", token), user.token);
  await page.goto("/recurring-rules");
  await expect(page.getByRole("heading", { name: "Voci ricorrenti" })).toBeVisible();
  // Utente nuovo: la lista è vuota (il messaggio compare solo dopo il caricamento)
  await expect(page.getByText("Nessuna voce ricorrente.")).toBeVisible();
}

/** Voci ricorrenti salvate per l'utente, lette dall'API: verifica cosa è stato davvero salvato. */
async function savedRules(request: APIRequestContext, user: TestUser): Promise<{ name: string; amount: string }[]> {
  const response = await request.get(`${API_URL}/recurring-rules`, { headers: authHeader(user.token) });
  expect(response.ok(), await response.text()).toBeTruthy();
  return (await response.json()).data;
}

test.describe("UC_RF_CF_2 - Gestire una Voce Ricorrente", () => {
  test("TC_5.1 flusso principale: voce sostenibile salvata dopo l'anteprima dell'impatto", async ({ page, request }) => {
    const user = await createUser(request, { currentBalance: "1500.00", safetyBuffer: "200.00" });
    await openRecurringRules(page, user);

    // Passi 1-3: l'utente apre il modulo e inserisce i dati della voce
    await page.getByRole("button", { name: "Nuova voce ricorrente" }).click();
    const form = page.getByRole("dialog", { name: "Nuova voce ricorrente" });
    await form.getByLabel("Nome").fill("Abbonamento palestra");
    await form.getByLabel("Tipo").selectOption({ label: "Uscita" });
    await form.getByLabel("Importo (€)").fill("30,00");
    await form.getByLabel("Categoria").selectOption({ label: "Svago" });
    await form.getByLabel("Frequenza").selectOption({ label: "Mensile" });
    // "Prima occorrenza" resta su oggi (valore predefinito), nessuna data di fine

    // Passi 4-5: il sistema simula la voce in memoria e mostra STS e rischio prima e dopo
    await form.getByRole("button", { name: "Continua" }).click();
    const preview = page.getByRole("dialog", { name: "Impatto sul tuo Safe-to-Spend" });
    await expect(preview).toBeVisible();
    await expect(preview.getByText("Prima", { exact: true })).toBeVisible();
    await expect(preview.getByText("Dopo", { exact: true })).toBeVisible();
    await expect(preview.getByText("Saldo minimo previsto con la nuova voce")).toBeVisible();
    // Voce sostenibile: nessun avviso sul Safety Buffer
    await expect(preview.getByText("sotto il Safety Buffer")).toHaveCount(0);

    // Passi 6-7: l'utente conferma e la voce viene salvata
    await preview.getByRole("button", { name: "Conferma e salva" }).click();
    await expect(page.getByRole("status")).toHaveText("Voce ricorrente salvata.");
    const row = page.getByRole("row", { name: /Abbonamento palestra/ });
    await expect(row).toBeVisible();
    await expect(row).toContainText("Svago");
    await expect(row).toContainText("Mensile");
    await expect(row).toContainText("Attiva");

    // Exit condition: la voce esiste davvero nel database
    const rules = await savedRules(request, user);
    expect(rules).toHaveLength(1);
    expect(rules[0].name).toBe("Abbonamento palestra");
    expect(Number(rules[0].amount)).toBe(30);
  });

  test("TC_5.1 eccezione 4.a2: dati non validi segnalati accanto ai campi, nessun salvataggio", async ({ page, request }) => {
    const user = await createUser(request);
    await openRecurringRules(page, user);

    await page.getByRole("button", { name: "Nuova voce ricorrente" }).click();
    const form = page.getByRole("dialog", { name: "Nuova voce ricorrente" });
    // Nome vuoto, importo zero, nessuna categoria
    await form.getByLabel("Importo (€)").fill("0");
    await form.getByRole("button", { name: "Continua" }).click();

    await expect(form.getByText("Il nome è obbligatorio")).toBeVisible();
    await expect(form.getByText("Inserisci un importo maggiore di zero, con al massimo due decimali")).toBeVisible();
    await expect(form.getByText("Seleziona una categoria")).toBeVisible();
    // Il sistema non passa all'anteprima e non salva nulla
    await expect(page.getByRole("dialog", { name: "Impatto sul tuo Safe-to-Spend" })).toHaveCount(0);
    expect(await savedRules(request, user)).toHaveLength(0);
  });

  test("TC_5.2 flusso alternativo 5.a2: voce rischiosa, avviso e ritorno al modulo senza salvare", async ({ page, request }) => {
    // Saldo 1.500,00 € e Safety Buffer 200,00 €: un affitto mensile di 1.400,00 € da oggi porta il saldo a 100,00 €
    const user = await createUser(request, { currentBalance: "1500.00", safetyBuffer: "200.00" });
    await openRecurringRules(page, user);

    await page.getByRole("button", { name: "Nuova voce ricorrente" }).click();
    const form = page.getByRole("dialog", { name: "Nuova voce ricorrente" });
    await form.getByLabel("Nome").fill("Affitto");
    await form.getByLabel("Importo (€)").fill("1400");
    await form.getByLabel("Categoria").selectOption({ label: "Casa" });
    await form.getByRole("button", { name: "Continua" }).click();

    // Passo 5.a2: livello Attenzione o Critico, avviso con la Data Critica e richiesta di conferma
    const preview = page.getByRole("dialog", { name: "Impatto sul tuo Safe-to-Spend" });
    await expect(preview.getByText(/Questa voce porta il saldo sotto il Safety Buffer il \d{2}\/\d{2}/)).toBeVisible();
    await expect(preview.getByRole("button", { name: "Conferma comunque" })).toBeVisible();

    // L'utente sceglie di modificare i dati: il modulo si riapre con i valori già inseriti
    await preview.getByRole("button", { name: "Modifica i dati" }).click();
    await expect(form).toBeVisible();
    await expect(form.getByLabel("Nome")).toHaveValue("Affitto");
    await expect(form.getByLabel("Importo (€)")).toHaveValue("1400");

    // Annulla: nessuna voce salvata
    await form.getByRole("button", { name: "Annulla" }).click();
    await expect(page.getByText("Nessuna voce ricorrente.")).toBeVisible();
    expect(await savedRules(request, user)).toHaveLength(0);
  });
});
