/**
 * Storage of the access token issued by POST /auth/login (RF_AUT_2).
 *
 * The token lives in localStorage under `safespend_token`, the key the module services already
 * read. Components that need to react to login/logout can subscribe with `onAuthChange`.
 */

export const TOKEN_KEY = "safespend_token";
const AUTH_EVENT = "safespend:auth-change";

const isBrowser = () => typeof window !== "undefined";

export function getToken(): string | null {
  if (!isBrowser()) return null;
  try {
    return window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string): void {
  if (!isBrowser()) return;
  window.localStorage.setItem(TOKEN_KEY, token);
  window.dispatchEvent(new Event(AUTH_EVENT));
}

/** Removes the token (logout, expired or revoked session). */
export function clearToken(): void {
  if (!isBrowser()) return;
  window.localStorage.removeItem(TOKEN_KEY);
  window.dispatchEvent(new Event(AUTH_EVENT));
}

/** Calls `listener` when the token changes, also in other tabs. Returns the unsubscribe. */
export function onAuthChange(listener: () => void): () => void {
  if (!isBrowser()) return () => {};
  const onStorage = (event: StorageEvent) => {
    if (event.key === TOKEN_KEY) listener();
  };
  window.addEventListener(AUTH_EVENT, listener);
  window.addEventListener("storage", onStorage);
  return () => {
    window.removeEventListener(AUTH_EVENT, listener);
    window.removeEventListener("storage", onStorage);
  };
}

/** Header to authenticate a request, empty when nobody is logged in. */
export function authHeader(): Record<string, string> {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/** Pages reachable without login. */
export const PUBLIC_ROUTES = ["/login", "/register"];

export function isPublicRoute(pathname: string): boolean {
  return PUBLIC_ROUTES.some((route) => pathname === route || pathname.startsWith(`${route}/`));
}
