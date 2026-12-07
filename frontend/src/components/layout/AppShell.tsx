"use client";

/**
 * Frame of every page: side menu with the sections of the app, the logged user and the logout.
 * The login and registration pages are shown without the frame. On narrow screens the menu
 * becomes a bar on top (RNF_USA_2: usable from 360 px without horizontal scrolling).
 */

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, type ReactNode } from "react";

import { AuthProvider, useAuth } from "@/components/layout/AuthProvider";
import { isPublicRoute } from "@/lib/auth";
import { NAV_ITEMS } from "@/lib/navigation";

import styles from "./shell.module.css";

export function AppShell({ children }: { children: ReactNode }) {
  return (
    <AuthProvider>
      <Frame>{children}</Frame>
    </AuthProvider>
  );
}

function Frame({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { status } = useAuth();

  if (isPublicRoute(pathname)) return <>{children}</>;

  if (status !== "authenticated") {
    return (
      <div className={styles.loading} role="status" aria-live="polite">
        Caricamento…
      </div>
    );
  }

  return (
    <div className={styles.shell}>
      <Sidebar pathname={pathname} />
      <main className={styles.main} id="contenuto">
        {children}
      </main>
    </div>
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
