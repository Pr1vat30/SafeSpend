"use client";

import type { ReactNode } from "react";

import styles from "./frame.module.css";

interface ScreenProps {
  eyebrow: string;
  title: string;
  subtitle: string;
  actions?: ReactNode;
  children: ReactNode;
}

/** Content of the calendar and assistant pages, inside the AppShell menu: header and content. */
export function Screen({ eyebrow, title, subtitle, actions, children }: ScreenProps) {
  return (
    <div className={styles.screen}>
      <div className={styles.page}>
        <div className={styles.header}>
          <div>
            <p className={`${styles.eyebrow} ${styles.mono}`}>{eyebrow}</p>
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
