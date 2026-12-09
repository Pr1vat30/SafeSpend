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

/**
 * Requests where a 401 means "wrong password", not "session expired": the session is kept.
 * DELETE /profile asks the password to confirm the account deletion (RF_AUT_4).
 */
const CREDENTIAL_REQUESTS = ["POST /auth/login", "POST /auth/register", "DELETE /profile"];

/** Sends the request with the JWT; on 401 of an authenticated request forgets the session. */
async function send(path: string, init?: RequestInit): Promise<Response> {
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
  const request = `${(init?.method ?? "GET").toUpperCase()} ${path}`;
  if (response.status === 401 && auth.Authorization && !CREDENTIAL_REQUESTS.includes(request)) {
    clearToken(); // expired or revoked session
  }
  return response;
}

/** Error message of a failed response, read from the envelope when there is one. */
async function failure(response: Response): Promise<ApiError> {
  try {
    const body = (await response.json()) as APIResponse<unknown>;
    return new ApiError(body.error ?? response.statusText, response.status, body.data ?? null);
  } catch {
    return new ApiError(response.statusText, response.status);
  }
}

/**
 * Downloads a file (e.g. the CSV export, RNF_PV_3) with the JWT of the logged user and returns
 * its content and the file name suggested by the server.
 */
export async function apiDownload(path: string): Promise<{ blob: Blob; filename: string | null }> {
  const response = await send(path, { headers: { Accept: "*/*" } });
  if (!response.ok) throw await failure(response);
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const filename = /filename="?([^";]+)"?/.exec(disposition)?.[1] ?? null;
  return { blob: await response.blob(), filename };
}

/**
 * Thin fetch wrapper: prefixes the API base URL, sends the JWT of the logged user and unwraps the
 * response envelope. When an authenticated request gets 401 (token expired after 60 minutes or
 * revoked by logout) the token is removed: the AuthProvider then sends the user to the login.
 */
export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await send(path, init);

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
