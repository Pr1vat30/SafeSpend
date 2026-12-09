"use client";

/**
 * Simulation section (UI_RC_2, UI_RC_3). First the What-if Simulator (UC_RF_PRE_2): one expense,
 * projection with and without it. From its outcome the Alternative Simulator (UC_RF_PRE_3) compares
 * the same expense paid now, later or in installments, and can apply the chosen mode.
 * Nothing is saved until a mode is applied (RNF_AF_1).
 */

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";

import { ApplyDialog } from "@/components/simulator/ApplyDialog";
import { RunwayChart, type ChartSeries } from "@/components/simulator/RunwayChart";
import { ScenarioCard } from "@/components/simulator/ScenarioCard";
import { SimulatorForm } from "@/components/simulator/SimulatorForm";
import { WhatIfForm } from "@/components/simulator/WhatIfForm";
import { WhatIfResult } from "@/components/simulator/WhatIfResult";
import {
  buildScenario,
  MODE_ORDER,
  SORT_LABELS,
  sortScenarios,
  type Scenario,
  type SortKey,
} from "@/components/simulator/scenarios";
import styles from "@/components/simulator/simulator.module.css";
import { errorMessage, formatDate } from "@/components/transactions/format";
import { Icon } from "@/components/ui/Icon";
import { formatMoney } from "@/components/ui/money";
import ui from "@/components/ui/ui.module.css";
import {
  simulationService,
  type Alternatives,
  type AlternativesInput,
  type SimulationContext,
  type WhatIfInput,
  type WhatIfResult as WhatIf,
} from "@/services/simulation-service";
import { transactionService, type Category } from "@/services/transaction-service";

const SERIES_COLORS: Record<Scenario["mode"], string> = {
  immediate: "#e4e4e7",
  postponed: "#a78bfa",
  installments: "#34d399",
};

const euro = (amount: number) => formatMoney(amount);

export default function SimulationPage() {
  const [context, setContext] = useState<SimulationContext | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [version, setVersion] = useState(0);

  // What-if Simulator (UC_RF_PRE_2)
  const [whatIf, setWhatIf] = useState<WhatIf | null>(null);
  const [simulating, setSimulating] = useState(false);
  const [whatIfError, setWhatIfError] = useState<string | null>(null);
  const [comparing, setComparing] = useState(false);
  const alternativesRef = useRef<HTMLDivElement>(null);

  // Alternative Simulator (UC_RF_PRE_3)
  const [result, setResult] = useState<Alternatives | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [sort, setSort] = useState<SortKey>("resilience");

  const [applyTarget, setApplyTarget] = useState<Scenario | null>(null);
  const [applying, setApplying] = useState(false);
  const [applyError, setApplyError] = useState<string | null>(null);
  const [appliedNotice, setAppliedNotice] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([simulationService.getContext(), transactionService.listCategories()])
      .then(([ctx, cats]) => {
        if (active) {
          setContext(ctx);
          setCategories(cats);
          setLoadError(null);
        }
      })
      .catch((e: unknown) => {
        if (active) setLoadError(errorMessage(e));
      });
    return () => {
      active = false;
    };
  }, [version]);

  useEffect(() => {
    if (comparing) alternativesRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [comparing]);

  const scenarios = useMemo(
    () =>
      result && context
        ? result.options.map((option) => buildScenario(option, result.expense, context, euro))
        : [],
    [result, context],
  );
  const inModeOrder = useMemo(() => sortScenarios(scenarios, "scenario"), [scenarios]);
  const sorted = useMemo(() => sortScenarios(scenarios, sort), [scenarios, sort]);

  async function handleSimulate(input: WhatIfInput) {
    setSimulating(true);
    setWhatIfError(null);
    setAppliedNotice(null);
    setComparing(false);
    setResult(null);
    try {
      setWhatIf(await simulationService.simulateExpense(input));
    } catch (e) {
      setWhatIf(null);
      setWhatIfError(errorMessage(e));
    } finally {
      setSimulating(false);
    }
  }

  /** UC_RF_PRE_2, step 9: the scenario is discarded, saved data are unchanged. */
  function closeSimulation() {
    setWhatIf(null);
    setComparing(false);
    setResult(null);
    setSubmitError(null);
  }

  async function handleCompare(input: AlternativesInput) {
    setSubmitting(true);
    setSubmitError(null);
    setAppliedNotice(null);
    try {
      setResult(await simulationService.compareAlternatives(input));
    } catch (e) {
      setSubmitError(errorMessage(e));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleApply(name: string) {
    if (!applyTarget || !result) return;
    setApplying(true);
    setApplyError(null);
    try {
      const applied = await simulationService.applyAlternative({
        ...result.expense,
        mode: applyTarget.mode,
        name,
      });
      setApplyTarget(null);
      closeSimulation();
      setAppliedNotice(
        applied.id_recurring_rule !== null
          ? `Piano a rate salvato: prima rata il ${formatDate(applied.payment_date)}. Safe-to-Spend e proiezione sono stati ricalcolati.`
          : `Spesa pianificata per il ${formatDate(applied.payment_date)}. Safe-to-Spend e proiezione sono stati ricalcolati.`,
      );
      setVersion((v) => v + 1);
    } catch (e) {
      setApplyError(errorMessage(e));
    } finally {
      setApplying(false);
    }
  }

  const dates = inModeOrder[0]?.option.projection.daily_balances.map((d) => d.date) ?? [];
  const series: ChartSeries[] = inModeOrder.map((scenario) => ({
    key: scenario.mode,
    label: scenario.seriesLabel,
    color: SERIES_COLORS[scenario.mode],
    balances: scenario.option.projection.daily_balances.map((d) => Number(d.balance)),
    highlight: scenario.mode === result?.best_mode,
  }));
  const categoryName = whatIf
    ? (categories.find((c) => c.id_category === whatIf.expense.id_category)?.name ?? null)
    : null;

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <div>
          <h1 className={styles.title}>Simulazione</h1>
          <p className={styles.sub}>
            Prima di comprare, scopri come cambierebbe il tuo saldo e confronta i modi di pagare.
          </p>
        </div>
      </header>

      {loadError && (
        <p className={ui.errorBox} role="alert">
          {loadError}{" "}
          <Link href="/profile" className={styles.inlineLink}>
            Vai al profilo finanziario
          </Link>
        </p>
      )}
      {!context && !loadError && <p className={ui.muted}>Caricamento…</p>}

      {context && (
        <>
          <dl className={styles.context} aria-label="Situazione attuale">
            <div>
              <dt>Saldo riconciliato al {formatDate(context.reconciliation_date)}</dt>
              <dd className={styles.num}>{formatMoney(context.reconciled_balance)}</dd>
            </div>
            <div>
              <dt>Safe-to-Spend oggi</dt>
              <dd className={styles.num}>{formatMoney(context.safe_to_spend)}</dd>
            </div>
            <div>
              <dt>Safety Buffer</dt>
              <dd className={styles.num}>{formatMoney(context.safety_buffer)}</dd>
            </div>
          </dl>

          {appliedNotice && (
            <p className={ui.notice} role="status">
              <Icon name="checkCircle" size={16} />
              {appliedNotice}
            </p>
          )}

          <WhatIfForm
            key={`whatif-${version}`}
            categories={categories}
            context={context}
            submitting={simulating}
            onSubmit={(input) => void handleSimulate(input)}
          />
          {whatIfError && (
            <p className={`${ui.errorBox} ${styles.blockGap}`} role="alert">
              {whatIfError}
            </p>
          )}

          {whatIf && (
            <WhatIfResult
              result={whatIf}
              safetyBuffer={context.safety_buffer}
              categoryName={categoryName}
              comparing={comparing}
              onCompare={() => setComparing(true)}
              onClose={closeSimulation}
            />
          )}
        </>
      )}

      {context && whatIf && comparing && (
        <div ref={alternativesRef} className={styles.alternatives}>
          {scenarios.length > 1 && (
            <div className={styles.header}>
              <h2 className={styles.sectionTitle}>Confronto scenari a parità di spesa</h2>
              <label className={styles.sort}>
                <span className={ui.muted}>Ordinamento per:</span>
                <select
                  className={ui.select}
                  value={sort}
                  onChange={(e) => setSort(e.target.value as SortKey)}
                >
                  {(Object.keys(SORT_LABELS) as SortKey[]).map((key) => (
                    <option key={key} value={key}>
                      {SORT_LABELS[key]}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          )}

          <SimulatorForm
            key={`${whatIf.expense.amount}-${whatIf.expense.expense_date}-${whatIf.expense.id_category}`}
            categories={categories}
            context={context}
            initial={whatIf.expense}
            submitting={submitting}
            serverError={submitError}
            onSubmit={(input) => void handleCompare(input)}
          />

          {result && (
            <>
              <section className={styles.grid} aria-label="Scenari a confronto">
                {sorted.map((scenario) => (
                  <ScenarioCard
                    key={scenario.mode}
                    scenario={scenario}
                    best={scenario.mode === result.best_mode && scenarios.length > 1}
                    euro={euro}
                    safetyBuffer={context.safety_buffer}
                    onApply={(target) => {
                      setApplyError(null);
                      setApplyTarget(target);
                    }}
                  />
                ))}
              </section>

              <section className={`${ui.card} ${styles.chartCard}`} aria-labelledby="runway-title">
                <div className={styles.chartHead}>
                  <div>
                    <h2 id="runway-title" className={styles.chartTitle}>
                      <Icon name="trend" size={18} />
                      Proiezione del saldo a {Math.max(dates.length - 1, 0)} giorni
                    </h2>
                    <p className={styles.sub}>
                      Il saldo previsto con ognuna delle {scenarios.length} modalità, con la soglia
                      del Safety Buffer in evidenza.
                    </p>
                  </div>
                  <ul className={styles.legend}>
                    {series.map((s) => (
                      <li key={s.key}>
                        <span
                          className={styles.swatch}
                          style={{ background: s.color }}
                          aria-hidden="true"
                        />
                        {s.label}
                      </li>
                    ))}
                    <li>
                      <span className={`${styles.swatch} ${styles.swatchDash}`} aria-hidden="true" />
                      Soglia Buffer ({euro(Number(context.safety_buffer))})
                    </li>
                  </ul>
                </div>

                <RunwayChart
                  dates={dates}
                  series={series}
                  buffer={Number(context.safety_buffer)}
                  euro={euro}
                />
              </section>

              <section className={styles.minGrid} aria-label="Punto minimo di cassa">
                {MODE_ORDER.map((mode) => inModeOrder.find((s) => s.mode === mode))
                  .filter((s): s is Scenario => s !== undefined)
                  .map((scenario) => (
                    <div key={scenario.mode} className={`${ui.card} ${styles.minCard}`}>
                      <p className={styles.eyebrow}>
                        Punto minimo di cassa (Scenario {scenario.letter})
                      </p>
                      <p
                        className={`${styles.minValue} ${styles.num} ${scenario.bufferGap < 0 ? styles.negative : styles.positive}`}
                      >
                        {euro(scenario.minimumBalance)}
                      </p>
                      <p className={styles.minNote}>
                        {scenario.bufferGap < 0
                          ? `Sotto il buffer di ${euro(Math.abs(scenario.bufferGap))}`
                          : `Margine sul buffer: ${euro(scenario.bufferGap)}`}{" "}
                        · {formatDate(scenario.criticalDate)}
                      </p>
                    </div>
                  ))}
              </section>

              <p className={styles.disclaimer}>{result.disclaimer}</p>
            </>
          )}
        </div>
      )}

      {applyTarget && (
        <ApplyDialog
          scenario={applyTarget}
          busy={applying}
          error={applyError}
          onConfirm={(name) => void handleApply(name)}
          onCancel={() => setApplyTarget(null)}
        />
      )}
    </div>
  );
}
