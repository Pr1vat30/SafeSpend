/*
 * MODELLO di un file di test end-to-end. Non viene eseguito (non finisce in .spec.ts).
 *
 * Per un nuovo caso d'uso:
 *   1. copialo in `e2e/uc_rf_<area>_<n>_<nome>.spec.ts` (nomi nella tabella di e2e/README.md);
 *   2. sostituisci codice del caso d'uso, nome e passi;
 *   3. un `test` per il flusso principale e uno per ogni flusso alternativo o eccezione che copri;
 *      nel titolo metti l'identificativo del test case della TCS nel formato TC_<n>.<m> del REQMP (es. "TC_3.1 ...");
 *   4. esegui `npx playwright test e2e/uc_rf_<area>_<n>*` con l'applicazione avviata.
 *
 * Selettori: preferisci getByRole, getByLabel e getByText (quello che vede l'utente) a classi CSS e id.
 */

import { expect, test } from "@playwright/test";

import { API_URL, authHeader, createUser } from "./helpers";

test.describe("UC_RF_XXX_N - Nome del caso d'uso", () => {
  test("TC_N.1 flusso principale: <cosa verifica>", async ({ page, request }) => {
    // Precondizioni (entry condition): dati preparati via API, più veloce e stabile della UI
    const user = await createUser(request, { currentBalance: "1500.00", safetyBuffer: "200.00" });
    await request.post(`${API_URL}/...`, { headers: authHeader(user.token), data: {} });

    // Passi del caso d'uso, eseguiti dalla UI
    await page.goto("/");
    // await loginUI(page, user);                      // dopo FE-01, vedi e2e/helpers.ts
    // await page.getByRole("link", { name: "..." }).click();
    // await page.getByLabel("Importo").fill("300");
    // await page.getByRole("button", { name: "..." }).click();

    // Exit condition: quello che l'utente deve vedere alla fine
    await expect(page.getByRole("heading", { name: "SafeSpend" })).toBeVisible();
  });

  test("TC_N.2 eccezione: <input non valido o condizione di errore>", async ({ page }) => {
    await page.goto("/");
    // ...
    // await expect(page.getByText("messaggio d'errore atteso")).toBeVisible();
  });
});
