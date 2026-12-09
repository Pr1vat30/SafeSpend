import { expect, test, type Page } from "@playwright/test";
import { API_URL, authHeader, createUser } from "./helpers";

async function openDashboard(page: Page, token: string) {
  await page.addInitScript((value) => localStorage.setItem("safespend_token", value), token);
  await page.goto("/dashboard");
  await expect(page.getByRole("heading", { name: "Dashboard personale" })).toBeVisible();
}

function in45Days(): string {
  const today = new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Rome" }).format(new Date());
  const day = new Date(today + "T12:00:00Z");
  day.setUTCDate(day.getUTCDate() + 45);
  return day.toISOString().slice(0, 10);
}

test.describe("UC_RF_CF_1 - Consultare la proiezione del saldo e lo STS", () => {
  test("TC_1.3 - Cambio di orizzonte, impatto sullo STS e dettaglio del giorno", async ({ page, request }) => {
    const user = await createUser(request, { currentBalance: "810.00", safetyBuffer: "300.00" });
    const headers = authHeader(user.token);
    const categories = await request.get(API_URL + "/categories", { headers });
    expect(categories.ok(), await categories.text()).toBeTruthy();
    const available: { id_category: number; name: string; type: string }[] = (await categories.json()).data;
    const transport = available.find((c) => c.name === "Trasporti" && c.type === "expense");
    if (!transport) throw new Error("Categoria di uscita Trasporti assente");

    const date = in45Days();
    const displayDate = date.split("-").reverse().join("/");
    const name = "Assicurazione auto E2E";
    const planned = await request.post(API_URL + "/planned-transactions", {
      headers,
      data: { name, type: "expense", amount: "300.00", id_category: transport.id_category, planned_date: date },
    });
    expect(planned.status(), await planned.text()).toBe(201);

    await openDashboard(page, user.token);
    const chart = page.getByRole("region", { name: "Proiezione del saldo" });
    const day = chart.getByRole("combobox", { name: "Giorno della proiezione" });
    const sts = page.locator("dl > div").filter({ has: page.getByText("Safe-to-Spend", { exact: true }) });
    const expenses = page.getByRole("region", { name: "Prossime uscite" });

    await expect(page.getByRole("button", { name: "30 giorni", exact: true })).toHaveAttribute("aria-pressed", "true");
    await expect(day.getByRole("option")).toHaveCount(30);
    await expect(sts).toContainText("510,00 €");
    await expect(sts).toContainText("17,00 € al giorno");
    await expect(expenses.getByText(name)).toHaveCount(0);

    const sixty = page.getByRole("button", { name: "60 giorni", exact: true });
    await sixty.click();
    await expect(sixty).toHaveAttribute("aria-pressed", "true");
    await expect(day.getByRole("option")).toHaveCount(60);
    await expect(chart).toContainText("Saldo minimo 510,00 € · Data critica " + displayDate);
    await expect(sts).toContainText("210,00 €");
    await expect(sts).toContainText("3,50 € al giorno");
    await expect(page.getByText("Rischio · Sostenibile", { exact: true })).toBeVisible();
    await expect(expenses.getByText(name, { exact: false })).toBeVisible();

    await day.selectOption(date);
    const detail = page.getByRole("region", { name: "Dettaglio giornaliero" });
    await expect(detail.getByRole("listitem")).toContainText(name);
    await expect(detail.getByRole("listitem")).toContainText("300,00 €");
    await expect(detail).toContainText("Saldo previsto a fine giornata 510,00 €");

    await page.reload();
    await expect(sixty).toHaveAttribute("aria-pressed", "true");
    await expect(day.getByRole("option")).toHaveCount(60);
    await expect(sts).toContainText("210,00 €");
  });

  test("TC_2.1 - Storico insufficiente e stima mensile assente", async ({ page, request }) => {
    const user = await createUser(request, { currentBalance: "300.00", safetyBuffer: "50.00" });
    await openDashboard(page, user.token);
    await expect(page.getByText("Proiezione senza spese variabili: inserisci una stima nel profilo")).toBeVisible();
    const chart = page.getByRole("region", { name: "Proiezione del saldo" });
    await expect(chart).toContainText("Saldo minimo 300,00 €");
    await expect(page.getByText("250,00 €", { exact: true })).toBeVisible();
    await expect(page.getByText("8,33 € al giorno", { exact: true })).toBeVisible();
  });
});
