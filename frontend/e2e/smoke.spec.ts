import { expect, test } from "@playwright/test";

import { API_URL, authHeader, createUser } from "./helpers";

/**
 * Smoke test: verifica che frontend, API e database rispondano prima dei test dei casi d'uso.
 * Tienilo: senza almeno un file *.spec.ts il job `e2e` della CI fallisce con "No tests found".
 */

test.describe("Smoke", () => {
  test("la home page si apre", async ({ page }) => {
    await page.goto("/");
    await expect(page).toHaveTitle(/SafeSpend/);
  });

  test("l'API risponde a /health", async ({ request }) => {
    const response = await request.get(`${API_URL}/health`);
    expect(response.ok()).toBeTruthy();
  });

  test("si può creare un utente di test e leggere il profilo", async ({ request }) => {
    const user = await createUser(request);
    const response = await request.get(`${API_URL}/auth/me`, { headers: authHeader(user.token) });
    expect(response.ok()).toBeTruthy();
    expect((await response.json()).data.email).toBe(user.email);
  });
});
