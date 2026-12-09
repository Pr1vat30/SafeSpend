"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { alertService, type Alert } from "@/services/planning-service";

import { formatDayMonth, loadErrorMessage } from "./format";
import { ALERT_TITLES } from "./labels";
import lists from "./lists.module.css";
import styles from "./planning.module.css";

/**
 * Colour of an alert. The API gives no risk level, so it is inferred from the type; for the risk
 * alert the message of Attenzione mentions the Safety Buffer, the one of Critico does not.
 */
function alertClass(alert: Alert): string {
  if (alert.type === "sts_drop") return lists.alertPrimary;
  if (alert.type === "risk_level" && !alert.message.includes("Safety Buffer")) return lists.alertCritical;
  return lists.alertWarn;
}

/** Open alerts with cause and amounts (UC_RF_CG_3, mock-up UI_RC_0). Reusable in the dashboard. */
export function AlertsPanel() {
  const [alerts, setAlerts] = useState<Alert[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [opened, setOpened] = useState<number | null>(null);

  useEffect(() => {
    let active = true;
    alertService
      .list()
      .then((result) => {
        if (active) {
          setAlerts(result);
          setError(null);
        }
      })
      .catch((e: unknown) => {
        if (active) setError(loadErrorMessage(e));
      });
    return () => {
      active = false;
    };
  }, []);

  /** Step 6-7: selecting an alert marks it as read and offers the next actions on the projection. */
  async function open(alert: Alert) {
    setOpened(alert.id_alert);
    if (alert.status !== "active") return;
    try {
      const read = await alertService.markRead(alert.id_alert);
      setAlerts((current) => (current ?? []).map((a) => (a.id_alert === read.id_alert ? read : a)));
    } catch (e) {
      setError(loadErrorMessage(e));
    }
  }

  return (
    // styles.screen carries the colour tokens, so the panel also works inside the dashboard.
    <section className={`${styles.screen} ${lists.section}`} aria-label="Alert">
      {error && (
        <p className={styles.errorBox} role="alert">
          {error}
        </p>
      )}
      {!alerts && !error && <p className={styles.muted}>Caricamento…</p>}
      {alerts?.length === 0 && <div className={`${styles.card} ${lists.empty}`}>Nessun alert: la tua proiezione è in ordine.</div>}
      <ul className={lists.list}>
        {alerts?.map((alert) => (
          <li key={alert.id_alert} className={`${lists.alert} ${alertClass(alert)} ${alert.status === "read" ? lists.alertRead : ""}`}>
            <div className={lists.alertBody}>
              <span className={`${styles.statLabel} ${styles.mono}`}>
                {ALERT_TITLES[alert.type]} · {formatDayMonth(alert.trigger_date)}
                {alert.status === "read" ? " · letto" : ""}
              </span>
              <p className={lists.alertMessage}>{alert.message}</p>
              {opened === alert.id_alert && (
                <div className={styles.actions}>
                  <Link href="/simulation" className={`${styles.btn} ${styles.btnSmall}`}>
                    Simula una spesa
                  </Link>
                  <Link href="/simulation" className={`${styles.btn} ${styles.btnSecondary} ${styles.btnSmall}`}>
                    Confronta alternative
                  </Link>
                </div>
              )}
            </div>
            <button type="button" className={`${styles.btn} ${styles.btnSecondary} ${styles.btnSmall}`} onClick={() => void open(alert)}>
              {opened === alert.id_alert ? "Aperto" : "Apri"}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
