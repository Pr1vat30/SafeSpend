"use client";

import type { ReactNode } from "react";

import type { RiskTone } from "./labels";
import styles from "./planning.module.css";

interface ScreenProps {
  title: string;
  subtitle: string;
  actions?: ReactNode;
  children: ReactNode;
}

export function Screen({ title, subtitle, actions, children }: ScreenProps) {
  return (
    <div className={styles.screen}>
      <div className={styles.page}>
        <div className={styles.header}>
          <div>
            <h1 className={styles.title}>{title}</h1>
            <p className={styles.subtitle}>{subtitle}</p>
          </div>
          {actions && <div className={styles.actions}>{actions}</div>}
        </div>
        {children}
      </div>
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
