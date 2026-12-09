"use client";

/**
 * What-if Simulator, outcome (UC_RF_PRE_2, step 7): risk level with colour and label, Saldo
 * Minimo, Data Critica, residual STS and the chart of the projections with and without the
 * expense (RF_PRE_2, RF_PRE_4). With Attenzione or Critico the Data Critica is marked on the
 * chart and "Confronta alternative" is highlighted (7.a1, 7.a2).
 */

import { formatDay, formatMoney } from "@/components/ui/money";
import ui from "@/components/ui/ui.module.css";
import type { RiskLevel, WhatIfResult as Result } from "@/services/simulation-service";

import { RunwayChart, type ChartSeries } from "./RunwayChart";
import styles from "./simulator.module.css";

const RISK_CLASS: Record<RiskLevel, string> = {
  Sostenibile: styles.riskSuccess,
  Attenzione: styles.riskWarning,
  Critico: styles.riskDanger,
};

const RISK_TEXT: Record<RiskLevel, string> = {
  Sostenibile: "Il saldo resta sopra il Safety Buffer per tutto l'orizzonte.",
  Attenzione: "Il saldo scende sotto il Safety Buffer, ma resta positivo.",
  Critico: "Il saldo diventa negativo: la spesa mette a rischio i pagamenti previsti.",
};

const euro = (amount: number) => formatMoney(amount);

interface WhatIfResultProps {
  result: Result;
  safetyBuffer: string;
  categoryName: string | null;
  comparing: boolean;
  onCompare: () => void;
  onClose: () => void;
}

export function RiskBadge({ level }: { level: RiskLevel }) {
  return (
    <span className={`${styles.risk} ${RISK_CLASS[level]}`}>
      <span className={styles.riskDot} aria-hidden="true" />
      {level}
    </span>
  );
}

export function WhatIfResult({
  result,
  safetyBuffer,
  categoryName,
  comparing,
  onCompare,
  onClose,
}: WhatIfResultProps) {
  const withExpense = result.projection_with_expense.daily_balances;
  const without = result.projection_without_expense.daily_balances;
  const dates = withExpense.map((d) => d.date);
  const series: ChartSeries[] = [
    {
      key: "without",
      label: "Senza la spesa",
      color: "#71717a",
      balances: without.map((d) => Number(d.balance)),
    },
    {
      key: "with",
      label: "Con la spesa",
      color: "#a78bfa",
      balances: withExpense.map((d) => Number(d.balance)),
      highlight: true,
    },
  ];
  const stsBefore = Number(result.safe_to_spend_before);
  const stsAfter = Number(result.residual_safe_to_spend);
  const minimum = Number(result.minimum_balance);
  const risky = result.risk_level !== "Sostenibile";

  return (
    <section className={`${ui.card} ${styles.whatIf}`} aria-labelledby="esito-simulazione">
      <header className={styles.whatIfHead}>
        <div>
          <p className={styles.eyebrow}>Esito della simulazione</p>
          <h2 id="esito-simulazione" className={styles.chartTitle}>
            Spesa di {euro(Number(result.expense.amount))} il {formatDay(result.expense.expense_date)}
            {categoryName ? ` · ${categoryName}` : ""}
          </h2>
        </div>
        <RiskBadge level={result.risk_level} />
      </header>

      <p className={styles.riskText} role="status">
        {RISK_TEXT[result.risk_level]}
        {result.risk_level_before !== result.risk_level &&
          ` Senza la spesa il livello sarebbe ${result.risk_level_before}.`}
      </p>

      <dl className={styles.outcome}>
        <div>
          <dt>Saldo Minimo</dt>
          <dd className={`${styles.num} ${minimum < 0 ? styles.negative : ""}`}>{euro(minimum)}</dd>
        </div>
        <div>
          <dt>Data Critica</dt>
          <dd className={styles.num}>{formatDay(result.critical_date)}</dd>
        </div>
        <div>
          <dt>Safe-to-Spend residuo</dt>
          <dd className={styles.num}>{euro(stsAfter)}</dd>
          <span className={styles.outcomeNote}>prima {euro(stsBefore)}</span>
        </div>
        <div>
          <dt>Safety Buffer</dt>
          <dd className={styles.num}>{euro(Number(safetyBuffer))}</dd>
        </div>
      </dl>

      {result.projection_with_expense.variable_expense_estimate_missing && (
        <p className={ui.muted}>
          Non ci sono ancora abbastanza transazioni per stimare le spese variabili: il calcolo
          potrebbe essere ottimistico. Puoi indicare una stima nel profilo.
        </p>
      )}

      <div>
        <ul className={styles.legend}>
          {series.map((s) => (
            <li key={s.key}>
              <span className={styles.swatch} style={{ background: s.color }} aria-hidden="true" />
              {s.label}
            </li>
          ))}
          <li>
            <span className={`${styles.swatch} ${styles.swatchDash}`} aria-hidden="true" />
            Safety Buffer ({euro(Number(safetyBuffer))})
          </li>
        </ul>
        <RunwayChart dates={dates} series={series} buffer={Number(safetyBuffer)} euro={euro} />
        <p className={styles.chartNote}>
          Il punto su ogni linea indica il saldo più basso
          {risky ? `: con la spesa è il ${formatDay(result.critical_date)}.` : "."}
        </p>
      </div>

      <div className={styles.whatIfActions}>
        {!comparing && (
          <button
            type="button"
            className={`${ui.button} ${risky ? ui.primary : ui.secondary}`}
            onClick={onCompare}
          >
            Confronta alternative
          </button>
        )}
        <button type="button" className={`${ui.button} ${ui.ghost}`} onClick={onClose}>
          Chiudi simulazione
        </button>
        {risky && !comparing && (
          <span className={ui.muted}>
            Pagare più avanti o a rate potrebbe tenerti sopra il Safety Buffer.
          </span>
        )}
      </div>
      <p className={styles.disclaimer}>{result.disclaimer}</p>
    </section>
  );
}
