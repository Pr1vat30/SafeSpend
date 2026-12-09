import Link from "next/link";
import { useEffect, useState } from "react";

import { NAV_ITEMS } from "@/lib/navigation";
import { dashboardService, type DashboardRead, type PendingIncome } from "@/services/dashboard-service";
import type { Horizon } from "@/services/profile-horizon-service";

import { euros, formatDay } from "./format";
import { ProjectionChart } from "./ProjectionChart";
import styles from "./DashboardOverview.module.css";

const horizons: Horizon[] = [30, 60, 90];

interface Props {
  dashboard: DashboardRead;
  updating: boolean;
  onHorizonChange: (days: Horizon) => void;
}

function PendingIncomeNotice({ asOf }: { asOf: string }) {
  const [rows, setRows] = useState<PendingIncome[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    dashboardService.getPendingIncomes(controller.signal).then(
      (incomes) => {
        if (!controller.signal.aborted) {
          setRows(incomes.filter((income) => income.planned_date < asOf));
        }
      },
      () => {
        if (!controller.signal.aborted) setFailed(true);
      },
    );
    return () => controller.abort();
  }, [asOf, attempt]);

  if (failed) {
    return (
      <p className={styles.warningBox} role="status">
        Impossibile caricare il dettaglio degli incassi in attesa.{" "}
        <button type="button" onClick={() => {
          setFailed(false);
          setAttempt((value) => value + 1);
        }}>Riprova</button>
      </p>
    );
  }
  if (!rows || rows.length === 0) return null;
  const plannedPage = NAV_ITEMS.find((item) => item.href === "/planned-transactions");
  return (
    <section className={styles.warningBox} aria-label="Entrate scadute in attesa di conferma">
      <ul>
        {rows.map((income) => (
          <li key={income.id_planned_transaction}>
            Hai ricevuto {euros(income.amount)} per «{income.name}», previsti il {formatDay(income.planned_date)}?
          </li>
        ))}
      </ul>
      <p>Conferma gli incassi ricevuti o sposta la data prevista.
        {plannedPage && <>{" "}<Link href={plannedPage.href}>Gestisci movimenti pianificati</Link></>}
      </p>
    </section>
  );
}

export function DashboardOverview({ dashboard, onHorizonChange, updating }: Props) {
  const projection = dashboard.projection;
  const horizon = projection.daily_balances.length;
  const age = dashboard.days_since_reconciliation;
  const ageLabel = age === 0 ? "oggi" : age === 1 ? "ieri" : `${age} giorni fa`;
  const riskClass = {
    Sostenibile: styles.sustainable,
    Attenzione: styles.warning,
    Critico: styles.critical,
  }[projection.risk_level];

  return (
    <>
      <header className={styles.header}>
        <div>
          <span className={`${styles.badge} ${riskClass}`}>Rischio · {projection.risk_level}</span>
          <h1>Dashboard personale</h1>
        </div>
        <fieldset className={styles.horizons} disabled={updating}>
          <legend>Orizzonte di proiezione <span role="status">{updating ? "· Aggiornamento…" : ""}</span></legend>
          {horizons.map((days) => (
            <button key={days} type="button" aria-pressed={days === horizon}
              onClick={() => { if (days !== horizon) onHorizonChange(days); }}>
              {days} giorni
            </button>
          ))}
        </fieldset>
      </header>

      <dl className={styles.metrics}>
        <div className={styles.card}>
          <dt>Safe-to-Spend</dt>
          <dd>{euros(projection.safe_to_spend)}</dd>
          <dd className={styles.detail}>{euros(projection.daily_safe_to_spend)} al giorno</dd>
        </div>
        <div className={styles.card}>
          <dt>Safety Buffer</dt><dd>{euros(dashboard.safety_buffer)}</dd>
          <dd className={styles.detail}>Soglia di sicurezza</dd>
        </div>
        <div className={styles.card}>
          <dt>Saldo riconciliato</dt><dd>{euros(dashboard.reconciled_balance)}</dd>
          <dd className={styles.detail}>Ultima riconciliazione {ageLabel} · {formatDay(dashboard.reconciliation_date)}</dd>
          {dashboard.reconciliation_reminder && <dd className={styles.notice}>Riconcilia il saldo per aggiornare la proiezione.</dd>}
        </div>
        <div className={styles.card}>
          <dt>STS legato a entrate pianificate</dt>
          <dd>{euros(dashboard.sts_from_planned_income)}</dd>
          <dd className={styles.detail}>Quota dello STS che dipende da incassi previsti</dd>
        </div>
      </dl>

      {projection.variable_expense_estimate_missing && (
        <p className={styles.warningBox}>Proiezione senza spese variabili: inserisci una stima nel profilo</p>
      )}
      {dashboard.pending_incomes > 0 && projection.daily_balances[0] && (
        <PendingIncomeNotice key={projection.daily_balances[0].date}
          asOf={projection.daily_balances[0].date} />
      )}

      <div className={styles.panel}>
        <ProjectionChart projection={projection} safetyBuffer={dashboard.safety_buffer} />
      </div>

      <div className={styles.lower}>
        <section className={styles.panel} aria-labelledby="upcoming-title">
          <h2 id="upcoming-title">Prossime uscite</h2>
          {dashboard.upcoming_expenses.length === 0 ? <p>Nessuna uscita prevista.</p> : (
            <ul className={styles.list}>
              {dashboard.upcoming_expenses.slice(0, 5).map((item) => (
                <li key={`${item.source}-${item.source_id}-${item.date}`}>
                  <div>{item.name}<small>{formatDay(item.date)} · {item.source === "recurring" ? "Ricorrente" : "Pianificata"}</small></div>
                  <strong>{euros(item.amount)}</strong>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className={styles.panel} aria-labelledby="alert-title">
          <h2 id="alert-title">Alert</h2>
          {/* FE-04 can mount the shared alert component here. */}
          {dashboard.alerts.length === 0 ? <p>Nessun alert da mostrare.</p> : (
            <ul className={styles.list}>
              {dashboard.alerts.map((alert) => (
                <li key={alert.id_alert}><div>{alert.message}<small>{formatDay(alert.trigger_date)} · {alert.status === "read" ? "Letto" : "Attivo"}</small></div></li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </>
  );
}
