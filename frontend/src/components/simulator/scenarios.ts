/** View models of the Alternative Simulator: maps the API options to what the cards and chart show. */

import { formatDate } from "@/components/transactions/format";
import type {
  AlternativesInput,
  PaymentMode,
  PaymentOption,
  RiskLevel,
  SimulationContext,
} from "@/services/simulation-service";

export const MODE_ORDER: PaymentMode[] = ["immediate", "postponed", "installments"];
const LETTERS: Record<PaymentMode, "A" | "B" | "C"> = {
  immediate: "A",
  postponed: "B",
  installments: "C",
};

export type Tone = "success" | "warning" | "danger";

/** Same labels and colours as the What-if result (RF_PRE_4, RNF_USA_1: colour plus label). */
const RISK: Record<RiskLevel, { label: string; tone: Tone }> = {
  Sostenibile: { label: "Sostenibile", tone: "success" },
  Attenzione: { label: "Attenzione", tone: "warning" },
  Critico: { label: "Critico", tone: "danger" },
};

const dayMonth = new Intl.DateTimeFormat("it-IT", { day: "2-digit", month: "short" });

/** "2026-12-01" -> "01 dic" */
export function dayMonthLabel(iso: string): string {
  return dayMonth.format(new Date(`${iso}T12:00:00`)).replace(".", "");
}

/** "2026-12-01" -> "01/12" */
export function shortDate(iso: string): string {
  const [, month, day] = iso.split("-");
  return `${day}/${month}`;
}

export interface Scenario {
  mode: PaymentMode;
  letter: "A" | "B" | "C";
  title: string;
  subtitle: string;
  chipLabel: string;
  seriesLabel: string;
  riskLabel: string;
  tone: Tone;
  stsAfter: number;
  /** Percentage change of the Safe-to-Spend against today, null when today's STS is zero. */
  stsChange: number | null;
  /** Minimum balance minus Safety Buffer: negative means the buffer is breached. */
  bufferGap: number;
  minimumBalance: number;
  criticalDate: string;
  dailySts: number;
  totalCost: number;
  stressText: string;
  option: PaymentOption;
}

function titles(option: PaymentOption, expense: AlternativesInput) {
  const taeg = Number(option.taeg ?? 0);
  switch (option.mode) {
    case "immediate":
      return {
        title: "Pagamento Immediato (Cash)",
        subtitle: "Addebito istantaneo sul conto principale.",
        chipLabel: "Spot",
        seriesLabel: "Scenario A (Cash Spot)",
      };
    case "postponed": {
      const when = dayMonthLabel(option.payment_date);
      return {
        title: expense.postpone_to_next_income
          ? `Posticipo al prossimo incasso (${when})`
          : `Posticipo al ${when}`,
        subtitle: expense.postpone_to_next_income
          ? "Spesa programmata in concomitanza con il flusso in ingresso."
          : "Spesa programmata alla data scelta, senza costi aggiuntivi.",
        chipLabel: "Pianificato",
        seriesLabel: `Scenario B (Posticipo ${when})`,
      };
    }
    case "installments": {
      const n = option.installments ?? 0;
     return {
        title: `Rateizzazione ${n}x ${taeg === 0 ? "a Tasso Zero" : `con TAEG ${taeg}%`}`,
        subtitle: `Spalmatura in ${n} tranche mensili identiche.`,
        chipLabel: `${n} mesi (${taeg}% TAEG)`,
        seriesLabel: `Scenario C (Rate ${n}x)`,
      };
    }
  }
}

function stressText(option: PaymentOption, euro: (n: number) => string, gap: number): string {
    const min = Number(option.minimum_balance);
    const base = `Saldo minimo previsto ${euro(min)} il ${formatDate(option.critical_date)}`;
    const buffer =
        gap < 0
            ? `, ${euro(Math.abs(gap))} sotto il Safety Buffer.`
            : `, ${euro(gap)} sopra il Safety Buffer.`;
    const daily = ` Safe-to-Spend giornaliero: ${euro(Number(option.projection.daily_safe_to_spend))}.`;
    const active = Number(option.active_installments_in_month);
    const rates = active > 0 ? ` Rate già attive nel mese: ${euro(active)}.` : "";
    return `${base}${buffer}${daily}${rates}`;
}

export function buildScenario(
    option: PaymentOption,
    expense: AlternativesInput,
    context: SimulationContext,
    euro: (n: number) => string,
): Scenario {
    const stsBefore = Number(context.safe_to_spend);
    const stsAfter = Number(option.projection.safe_to_spend);
    const minimumBalance = Number(option.minimum_balance);
    const bufferGap = minimumBalance - Number(context.safety_buffer);
    const risk = RISK[option.risk_level];
    const text = titles(option, expense);

    return {
        mode: option.mode,
        letter: LETTERS[option.mode],
        ...text,
        riskLabel: risk.label,
        tone: risk.tone,
        stsAfter,
        stsChange: stsBefore === 0 ? null : ((stsAfter - stsBefore) / stsBefore) * 100,
        bufferGap,
        minimumBalance,
        criticalDate: option.critical_date,
        dailySts: Number(option.projection.daily_safe_to_spend),
        totalCost: Number(option.total_cost),
        stressText: stressText(option, euro, bufferGap),
        option,
    };
}

    export type SortKey = "scenario" | "resilience" | "cost";

    export const SORT_LABELS: Record<SortKey, string> = {
        scenario: "Ordine degli scenari",
        resilience: "Resilienza finanziaria",
        cost: "Costo totale",
    };

    export function sortScenarios(scenarios: Scenario[], key: SortKey): Scenario[] {
        const list = [...scenarios];
        if (key === "resilience") return list.sort((a, b) => b.minimumBalance - a.minimumBalance);
        if (key === "cost") return list.sort((a, b) => a.totalCost - b.totalCost);
        return list.sort((a, b) => MODE_ORDER.indexOf(a.mode) - MODE_ORDER.indexOf(b.mode));
    }
