"use client";

/**
 * Session of the logged user, shared by every page.
 *
 * - The token in localStorage is observed with useSyncExternalStore: login, logout and a 401 from
 *   any API call (token expired or revoked, see lib/api-client.ts) update every page at once.
 * - With a token, GET /auth/me checks that it is still valid and gives the user.
 * - Protected pages without a session go to /login (RF_AUT_3: after logout no reserved page is
 *   reachable), then back to the page that was asked.
 */

import { usePathname, useRouter } from "next/navigation";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from "react";

import { clearToken, getToken, isPublicRoute, onAuthChange } from "@/lib/auth";
import { authService } from "@/services/auth-service";
import type { User } from "@/types/auth";

type Status = "loading" | "authenticated" | "anonymous";

interface AuthContextValue {
  status: Status;
  user: User | null;
  logout: () => Promise<void>;
  /** RF_AUT_4: the account no longer exists; forget the session and show the login. */
  accountDeleted: () => void;
}

/** Why the session ended on purpose: shown as a notice on the login page. */
type ExitReason = "logout" | "deleted";

const AuthContext = createContext<AuthContextValue | null>(null);

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth() must be used inside <AuthProvider>");
  return value;
}

const noSubscription = () => () => {};

/** The session checked for a given token: the user, or null if /auth/me failed. */
interface CheckedSession {
  token: string;
  user: User | null;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const hydrated = useSyncExternalStore(noSubscription, () => true, () => false);
  const token = useSyncExternalStore(onAuthChange, getToken, () => null);
  const [checked, setChecked] = useState<CheckedSession | null>(null);
  const exitReason = useRef<ExitReason | null>(null);
  const wasAuthenticated = useRef(false);

  // Validate each new token once.
  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    authService
      .me()
      .then((user) => !cancelled && setChecked({ token, user }))
      .catch(() => !cancelled && setChecked({ token, user: null }));
    return () => {
      cancelled = true;
    };
  }, [token]);

  let status: Status = "loading";
  if (hydrated && !token) status = "anonymous";
  else if (token && checked?.token === token) status = checked.user ? "authenticated" : "anonymous";
  const user = status === "authenticated" ? (checked?.user ?? null) : null;

  // Guard: a protected page without a session goes to the login, then back here.
  useEffect(() => {
    if (status === "authenticated") {
      wasAuthenticated.current = true;
      return;
    }
    if (status !== "anonymous" || isPublicRoute(pathname)) return;
    const reason = exitReason.current;
    // After a deletion the page asked has no meaning any more: no "next".
    const params = new URLSearchParams(reason === "deleted" ? {} : { next: pathname });
    if (reason) params.set(reason, "1");
    else if (wasAuthenticated.current) params.set("expired", "1");
    wasAuthenticated.current = false;
    exitReason.current = null;
    router.replace(`/login?${params.toString()}`);
  }, [status, pathname, router]);

  const logout = useCallback(async () => {
    exitReason.current = "logout";
    await authService.logout(); // always removes the token, even if the server call fails
  }, []);

  const accountDeleted = useCallback(() => {
    exitReason.current = "deleted";
    clearToken();
  }, []);

  const value = useMemo(
    () => ({ status, user, logout, accountDeleted }),
    [status, user, logout, accountDeleted],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
