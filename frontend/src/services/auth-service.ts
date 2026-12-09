/**
 * Authentication endpoints of the profile module (SS1): RF_AUT_1, RF_AUT_2, RF_AUT_3.
 */

import { apiFetch } from "@/lib/api-client";
import { clearToken, setToken } from "@/lib/auth";
import type { RegisterInput, TokenResponse, User } from "@/types/auth";

export const authService = {
  /** RF_AUT_1: creates the account (409 if the email is already registered). */
  register(input: RegisterInput): Promise<User> {
    return apiFetch<User>("/auth/register", { method: "POST", body: JSON.stringify(input) });
  },

  /** RF_AUT_2: stores the JWT (60 minutes). 401 wrong credentials, 423 account locked. */
  async login(email: string, password: string): Promise<TokenResponse> {
    const token = await apiFetch<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setToken(token.access_token);
    return token;
  },

  /** RF_AUT_3: revokes the token on the server and always forgets it in the browser. */
  async logout(): Promise<void> {
    try {
      await apiFetch<null>("/auth/logout", { method: "POST" });
    } finally {
      clearToken();
    }
  },

  /** The authenticated user, used to check that the stored session is still valid. */
  me(): Promise<User> {
    return apiFetch<User>("/auth/me");
  },
};
