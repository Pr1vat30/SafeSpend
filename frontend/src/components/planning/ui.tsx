"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import type { RiskTone } from "./labels";
import styles from "./planning.module.css";

const TABS = [
  { href: "/recurring-rules", label: "Voci ricorrenti" },
  { href: "/planned-transactions", label: "Movimenti pianificati" },
  { href: "/alerts", label: "Alert" },
];

interface ScreenProps {
  eyebrow: string;
  title: string;
  subtitle: string;
  actions?: ReactNode;
  children: ReactNode;
}

/**
 * Page frame of the planning module, shown inside the AppShell: tabs of the three sections,
 * header and content. Brand and main menu come from the AppShell, so they are not repeated here.
 */
export function Screen({ eyebrow, title, subtitle, actions, children }: ScreenProps) {
  const pathname = usePathname();
  return (
    <div className={styles.screen}>
      <header className={styles.topbar}>
        <nav className={styles.tabs} aria-label="Pianificazione">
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

const BADGE_CLASS: Record<"neutral" | "primary" | RiskTone, string> = {
  neutral: "",
  primary: styles.badgePrimary,
  ok: styles.badgeOk,
  warn: styles.badgeWarn,
  critical: styles.badgeCritical,
};

export function Badge({ tone = "neutral", children }: { tone?: "neutral" | "primary" | RiskTone; children: ReactNode }) {
  return <span className={`${styles.badge} ${BADGE_CLASS[tone]}`}>{children}</span>;
}

export function StatCard({ label, value, hint, tone }: { label: string; value: string; hint?: string; tone?: "positive" }) {
  return (
    <div className={styles.card}>
      <div className={`${styles.statLabel} ${styles.mono}`}>{label}</div>
      <div className={`${styles.statValue} ${tone === "positive" ? styles.positive : ""}`}>{value}</div>
      {hint && <div className={styles.statHint}>{hint}</div>}
    </div>
  );
}
