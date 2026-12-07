import { authHeader, clearToken } from "@/lib/auth";
import { config } from "@/lib/config";
import type { APIResponse } from "@/types/api";

/** Error raised when the backend returns `success: false` or a non-2xx status. */
export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    /** For 422: the invalid fields reported by the backend. */
    public readonly details: unknown = null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const UNREACHABLE = "Il server non è raggiungibile: riprova tra poco";

/** Endpoints where a 401 means "wrong credentials", not "session expired". */
const CREDENTIAL_ENDPOINTS = ["/auth/login", "/auth/register"];

/**
 * Thin fetch wrapper: prefixes the API base URL, sends the JWT of the logged user and unwraps the
 * response envelope. When an authenticated request gets 401 (token expired after 60 minutes or
 * revoked by logout) the token is removed: the AuthProvider then sends the user to the login.
 */
export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const auth = authHeader();
  let response: Response;
  try {
    response = await fetch(`${config.apiUrl}${config.apiPrefix}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...auth, ...init?.headers },
    });
  } catch {
    throw new ApiError(UNREACHABLE, 0);
  }

  if (response.status === 401 && auth.Authorization && !CREDENTIAL_ENDPOINTS.includes(path)) {
    clearToken(); // expired or revoked session
  }

  let body: APIResponse<T> | null = null;
  try {
    body = (await response.json()) as APIResponse<T>;
  } catch {
    // Not JSON (e.g. a proxy error page): fall back to the HTTP status text.
  }

  if (!response.ok || !body?.success) {
    throw new ApiError(body?.error ?? response.statusText, response.status, body?.data ?? null);
  }
  return body.data as T;
}
