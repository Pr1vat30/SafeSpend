"use client";

import { useState } from "react";

import type { PlannedTransaction } from "@/services/planning-service";

import { formatDate, formatEuro, todayIso } from "./format";
import { Field } from "./dialog";
import lists from "./lists.module.css";
import styles from "./planning.module.css";

interface PendingIncomesProps {
  items: PlannedTransaction[];
  busy: boolean;
  onConfirm: (income: PlannedTransaction, received: boolean) => void;
  onPostpone: (income: PlannedTransaction, newDate: string) => void;
}

/** Planned incomes that reached their date: the user confirms, rejects or postpones them (RF_CF_6). */
export function PendingIncomes({ items, busy, onConfirm, onPostpone }: PendingIncomesProps) {
  const [postponing, setPostponing] = useState<number | null>(null);
  const [newDate, setNewDate] = useState("");

  if (items.length === 0) return null;
  const today = todayIso();

  return (
    <section className={lists.section} aria-label="Incassi in attesa">
      <h2 className={lists.sectionTitle}>Incassi da confermare</h2>
      <ul className={lists.list}>
        {items.map((income) => (
          <li key={income.id_planned_transaction} className={`${lists.alert} ${lists.alertPrimary}`}>
            <div className={lists.alertBody}>
              <p className={lists.alertMessage}>
                «{income.name}» – {formatEuro(income.amount)} previsti il {formatDate(income.planned_date)}
              </p>
              <span className={styles.muted}>L&apos;hai ricevuto?</span>
              {postponing === income.id_planned_transaction && (
                <div className={lists.inline}>
                  <Field label="Nuova data">
                    <input type="date" value={newDate} min={today} onChange={(e) => setNewDate(e.target.value)} />
                  </Field>
                  <button
                    type="button"
                    className={`${styles.btn} ${styles.btnSmall}`}
                    disabled={busy || newDate === ""}
                    onClick={() => {
                      onPostpone(income, newDate);
                      setPostponing(null);
                    }}
                  >
                    Conferma rinvio
                  </button>
                </div>
              )}
            </div>
            <div className={styles.actions}>
              <button type="button" className={`${styles.btn} ${styles.btnSmall}`} disabled={busy} onClick={() => onConfirm(income, true)}>
                Sì, ricevuto
              </button>
              <button type="button" className={`${styles.btn} ${styles.btnSecondary} ${styles.btnSmall}`} disabled={busy} onClick={() => onConfirm(income, false)}>
                Non arriva
              </button>
              <button
                type="button"
                className={`${styles.btn} ${styles.btnGhost} ${styles.btnSmall}`}
                disabled={busy}
                onClick={() => {
                  setPostponing(income.id_planned_transaction);
                  setNewDate("");
                }}
              >
                Rinvia
              </button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
