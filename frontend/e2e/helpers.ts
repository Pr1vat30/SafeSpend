import type { APIRequestContext } from "@playwright/test";
import { expect } from "@playwright/test";

/**
 * Funzioni comuni ai test end-to-end.
 *
 * In CI il database parte vuoto (niente seed): ogni test crea il proprio utente con `createUser`,
 * così i test non dipendono l'uno dall'altro e possono girare in parallelo.
 */

// Indirizzo dell'API: stesso default di docker-compose.yml (BACKEND_PORT=8000)
export const API_URL = process.env.API_URL ?? "http://localhost:8000/api/v1";

// Rispetta RF_AUT_1: almeno 8 caratteri, una lettera e una cifra
export const TEST_PASSWORD = "E2eTest2026";

export interface TestUser {
  email: string;
  password: string;
  token: string;
}

/** Email diversa a ogni chiamata, così due test non usano mai lo stesso account. */
export function uniqueEmail(prefix = "e2e"): string {
  return `${prefix}.${Date.now()}.${Math.floor(Math.random() * 1e6)}@example.com`;
}

/**
 * Registra un utente tramite l'API (RF_AUT_1), esegue il login (RF_AUT_2) e, se `setup` è vero,
 * completa la configurazione iniziale (RF_AUT_5) con saldo e Safety Buffer indicati.
 * Restituisce email, password e token JWT da usare nelle chiamate API del test.
 */
export async function createUser(
  request: APIRequestContext,
  options: { setup?: boolean; currentBalance?: string; safetyBuffer?: string } = {},
): Promise<TestUser> {
  const { setup = true, currentBalance = "1500.00", safetyBuffer = "200.00" } = options;
  const email = uniqueEmail();

  const registered = await request.post(`${API_URL}/auth/register`, {
    data: {
      name: "Test",
      surname: "E2E",
      email,
      password: TEST_PASSWORD,
      privacy_accepted: true,
      disclaimer_accepted: true,
      is_adult: true,
    },
  });
  expect(registered.status(), await registered.text()).toBe(201);

  const logged = await request.post(`${API_URL}/auth/login`, {
    data: { email, password: TEST_PASSWORD },
  });
  expect(logged.ok(), await logged.text()).toBeTruthy();
  const token: string = (await logged.json()).data.access_token;

  if (setup) {
    const configured = await request.post(`${API_URL}/profile/setup`, {
      headers: authHeader(token),
      data: { current_balance: currentBalance, safety_buffer: safetyBuffer },
    });
    expect(configured.ok(), await configured.text()).toBeTruthy();
  }

  return { email, password: TEST_PASSWORD, token };
}

/** Header da passare alle chiamate API autenticate: `request.get(url, { headers: authHeader(t) })`. */
export function authHeader(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

/*
 * TODO (FE-01): quando la pagina di login sarà in main, aggiungere qui `loginUI(page, user)`,
 * che compila il form di login e attende la dashboard. Fino ad allora i test possono preparare
 * i dati via API con `createUser` e verificare le pagine pubbliche.
 */
