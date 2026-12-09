import { Icon, type IconName } from "@/components/ui/Icon";
import ui from "@/components/ui/ui.module.css";

import type { Scenario } from "./scenarios";
import { dayMonthLabel } from "./scenarios";
import styles from "./simulator.module.css";

interface ScenarioCardProps {
  scenario: Scenario;
  best: boolean;
  euro: (amount: number) => string;
  safetyBuffer: string;
  onApply: (scenario: Scenario) => void;
}

const CHIP_ICON: Record<Scenario["mode"], IconName> = {
  immediate: "zap",
  postponed: "calendarCheck",
  installments: "card",
};

function formatChange(change: number | null): string {
  if (change === null) return "n.d.";
  if (Math.abs(change) < 0.05) return "Invariato";
  const sign = change > 0 ? "+" : "−";
  return `${sign}${Math.abs(change).toFixed(1).replace(".", ",")}%`;
}

function ctaLabel(scenario: Scenario): { text: string; icon: IconName } {
  switch (scenario.mode) {
    case "immediate":
      return { text: "Applica questo scenario", icon: "arrowRight" };
    case "postponed":
      return { text: `Pianifica per il ${dayMonthLabel(scenario.option.payment_date)}`, icon: "calendarCheck" };
    case "installments":
      return { text: `Configura piano ${scenario.option.installments}x`, icon: "card" };
  }
}

export function ScenarioCard({ scenario, best, euro, safetyBuffer, onApply }: ScenarioCardProps) {
  const { option } = scenario;
  const protectedBuffer = scenario.bufferGap >= 0;
  const cta = ctaLabel(scenario);
  const change = formatChange(scenario.stsChange);

  return (
    <article className={`${ui.card} ${styles.scenario} ${best ? styles.scenarioBest : ""}`}>
      <header className={styles.scenarioHead}>
        <span className={styles.scenarioTag}>Scenario {scenario.letter}</span>
        <span className={styles.chips}>
          {best && <span className={`${ui.badge} ${ui.badgePrimary}`}>Migliore tenuta</span>}
          <span className={`${ui.badge} ${scenario.mode === "postponed" ? ui.badgeSuccess : ""}`}>
            {scenario.mode === "postponed" ? (
              <span className={ui.dot} aria-hidden="true" />
            ) : (
              <Icon name={CHIP_ICON[scenario.mode]} size={12} />
            )}
            {scenario.chipLabel}
          </span>
        </span>
      </header>

      <div>
        <h3 className={styles.scenarioTitle}>{scenario.title}</h3>
        <p className={styles.scenarioSub}>{scenario.subtitle}</p>
      </div>

      <dl className={styles.metrics}>
        {scenario.mode === "installments" && (
          <>
            <div className={styles.metric}>
              <dt>Rata mensile</dt>
              <dd className={styles.num}>
                {euro(Number(option.installment_amount ?? 0))} / mese ({option.installments} rate)
              </dd>
            </div>
            <div className={styles.metric}>
              <dt>Tasso applicato</dt>
              <dd className={styles.num}>TAEG {Number(option.taeg ?? 0)}%</dd>
            </div>
            <div className={styles.metric}>
              <dt>Costo totale rate</dt>
              <dd className={styles.num}>{euro(scenario.totalCost)}</dd>
            </div>
          </>
        )}
        <div className={styles.metric}>
          <dt>Safe-to-Spend residuo</dt>
          <dd className={`${styles.num} ${styles.strong}`}>{euro(scenario.stsAfter)}</dd>
        </div>
        <div className={styles.metric}>
          <dt>Variazione</dt>
          <dd className={`${styles.num} ${scenario.stsChange !== null && scenario.stsChange < -0.05 ? styles.negative : ""}`}>
            {change}
          </dd>
        </div>
        <div className={styles.metric}>
          <dt>Safety Buffer</dt>
          <dd className={protectedBuffer ? styles.protected : styles.breached}>
            <Icon name={protectedBuffer ? "shieldCheck" : "shield"} size={16} />
            <span className={styles.num}>
              {protectedBuffer
                ? `Protetto (${euro(Number(safetyBuffer))})`
                : `Sotto di ${euro(Math.abs(scenario.bufferGap))}`}
            </span>
          </dd>
        </div>
      </dl>

      <div className={`${styles.stress} ${styles[`stress_${scenario.tone}`]}`}>
        <div className={styles.stressHead}>
          <span className={styles.eyebrow}>Indice di stress</span>
          <strong className={styles.stressLevel}>{scenario.riskLabel}</strong>
        </div>
        <p>{scenario.stressText}</p>
      </div>

      <button
        type="button"
        className={`${ui.button} ${ui.block} ${best ? ui.primary : ui.secondary}`}
        onClick={() => onApply(scenario)}
      >
        {cta.text}
        <Icon name={cta.icon} size={16} />
      </button>
    </article>
  );
}