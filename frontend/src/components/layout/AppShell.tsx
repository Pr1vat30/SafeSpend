"use client";

/**
 * Frame of every page: side menu with the sections of the app, the logged user and the logout.
 * The login, registration and initial setup pages are shown without the frame. On narrow screens the menu
 * becomes a bar on top (RNF_USA_2: usable from 360 px without horizontal scrolling).
 */

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

import { AuthProvider, useAuth } from "@/components/layout/AuthProvider";
import { isPublicRoute } from "@/lib/auth";
import { NAV_ITEMS } from "@/lib/navigation";
import { profileService } from "@/services/profile-service";

import styles from "./shell.module.css";

export function AppShell({ children }: { children: ReactNode }) {
  return (
    <AuthProvider>
      <Frame>{children}</Frame>
    </AuthProvider>
  );
}

function Loading() {
  return (
    <div className={styles.loading} role="status" aria-live="polite">
      Caricamento…
    </div>
  );
}

function Frame({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { status, user } = useAuth();

  if (isPublicRoute(pathname)) return <>{children}</>;
  if (status !== "authenticated" || !user) return <Loading />;

  return (
    <SetupGate key={user.id_user} pathname={pathname}>
      {children}
    </SetupGate>
  );
}

function Shell({ pathname, children }: { pathname: string; children: ReactNode }) {
  return (
    <div className={styles.shell}>
      <Sidebar pathname={pathname} />
      <main className={styles.main} id="contenuto">
        {children}
      </main>
    </div>
  );
}

// ---- Initial setup (RF_AUT_5) ---------------------------------------------------------------

const SETUP_ROUTE = "/setup";

const SetupContext = createContext<() => void>(() => {});

/** Called by the setup page once the first balance is saved: the app becomes available. */
export function useSetupCompleted(): () => void {
  return useContext(SetupContext);
}

/**
 * Until the first balance is entered STS and simulations are not available (RF_AUT_5): every page
 * goes to /setup, shown without the menu. After the setup /setup goes back to the dashboard.
 */
function SetupGate({ pathname, children }: { pathname: string; children: ReactNode }) {
  const router = useRouter();
  const [completed, setCompleted] = useState<boolean | null>(null);

  useEffect(() => {
    let cancelled = false;
    profileService
      .get()
      .then((profile) => !cancelled && setCompleted(profile.setup_completed))
      // Profile not readable: do not lock the user out, every page shows its own error.
      .catch(() => !cancelled && setCompleted(true));
    return () => {
      cancelled = true;
    };
  }, []);

  const onSetupPage = pathname === SETUP_ROUTE;
  useEffect(() => {
    if (completed === false && !onSetupPage) router.replace(SETUP_ROUTE);
    if (completed === true && onSetupPage) router.replace("/");
  }, [completed, onSetupPage, router]);

  const markCompleted = useCallback(() => setCompleted(true), []);

  if (completed === null || completed === onSetupPage) return <Loading />;
  return (
    <SetupContext.Provider value={markCompleted}>
      {/* The setup page is a single card without the menu, like login and registration. */}
      {onSetupPage ? children : <Shell pathname={pathname}>{children}</Shell>}
    </SetupContext.Provider>
  );
}

function isActive(pathname: string, href: string): boolean {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);
}

function Sidebar({ pathname }: { pathname: string }) {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const [leaving, setLeaving] = useState(false);

  const onLogout = async () => {
    setLeaving(true);
    await logout();
  };

  return (
    <aside className={styles.sidebar}>
      <div className={styles.brandRow}>
        <Link href="/" className={styles.brand}>
          SafeSpend
        </Link>
        <button
          type="button"
          className={styles.menuToggle}
          aria-expanded={open}
          aria-controls="menu-principale"
          onClick={() => setOpen((value) => !value)}
        >
          {open ? "Chiudi" : "Menu"}
        </button>
      </div>

      <div id="menu-principale" className={`${styles.menu} ${open ? styles.menuOpen : ""}`}>
        <nav aria-label="Sezioni" className={styles.nav}>
          {NAV_ITEMS.map((item) => {
            const active = isActive(pathname, item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`${styles.navLink} ${active ? styles.navLinkActive : ""}`}
                aria-current={active ? "page" : undefined}
                onClick={() => setOpen(false)}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className={styles.account}>
          {user && (
            <div className={styles.user}>
              <span className={styles.userName}>
                {user.name} {user.surname}
              </span>
              <span className={styles.userEmail}>{user.email}</span>
            </div>
          )}
          <button type="button" className={styles.logout} onClick={onLogout} disabled={leaving}>
            {leaving ? "Uscita…" : "Esci"}
          </button>
        </div>
      </div>
    </aside>
  );
}
