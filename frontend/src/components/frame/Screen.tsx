"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import styles from "./frame.module.css";

const TABS = [
  { href: "/calendar", label: "Calendario" },
  { href: "/assistant", label: "Assistente" },
];

interface ScreenProps {
  eyebrow: string;
  title: string;
  subtitle: string;
  actions?: ReactNode;
  children: ReactNode;
}

/** Page frame of the calendar and the assistant: top bar, header and content. */
export function Screen({ eyebrow, title, subtitle, actions, children }: ScreenProps) {
  const pathname = usePathname();
  return (
    <div className={styles.screen}>
      <header className={styles.topbar}>
        <Link href="/" className={styles.brand}>
          SafeSpend
        </Link>
        <nav className={styles.tabs} aria-label="Sezioni">
          {TABS.map((tab) => (
            <Link
              key={tab.href}
              href={tab.href}
              className={`${styles.tab} ${pathname === tab.href ? styles.tabActive : ""}`}
              aria-current={pathname === tab.href ? "page" : undefined}
            >
              {tab.label}
            </Link>
          ))}
        </nav>
      </header>
      <main className={styles.page}>
        <div className={styles.header}>
          <div>
            <p className={`${styles.eyebrow} ${styles.mono}`}>{eyebrow}</p>
            <h1 className={styles.title}>{title}</h1>
            <p className={styles.subtitle}>{subtitle}</p>
          </div>
          {actions && <div className={styles.actions}>{actions}</div>}
        </div>
        {children}
      </main>
    </div>
  );
}

export type Tone = "neutral" | "primary" | "ok" | "warn" | "critical";

const BADGE_CLASS: Record<Tone, string> = {
  neutral: "",
  primary: styles.badgePrimary,
  ok: styles.badgeOk,
  warn: styles.badgeWarn,
  critical: styles.badgeCritical,
};

export function Badge({ tone = "neutral", children }: { tone?: Tone; children: ReactNode }) {
  return <span className={`${styles.badge} ${BADGE_CLASS[tone]}`}>{children}</span>;
}

/** Risk level labels come from the backend in Italian (Sostenibile, Attenzione, Critico). */
export function riskTone(level: string): Tone {
  if (level === "Critico") return "critical";
  if (level === "Attenzione") return "warn";
  return "ok";
}
