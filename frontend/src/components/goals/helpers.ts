import type { Tone } from "@/components/simulator/scenarios";
import type { Goal, GoalFrequency } from "@/services/goal-service";

const longDate = new Intl.DateTimeFormat("it-IT", { day: "2-digit", month: "short", year: "numeric" });

/** "2026-10-12" -> "12 ott 2026" */
export function formatLongDate(iso: string): string {
  return longDate.format(new Date(`${iso}T12:00:00`)).replace(/\./g, "");
}

function dayNumber(iso: string): number {
  const [year, month, day] = iso.split("-").map(Number);
  return Date.UTC(year, month - 1, day) / 86_400_000;
}

export const FREQUENCY_LABELS: Record<GoalFrequency, string> = {
  weekly: "Settimanale",
  monthly: "Mensile",
};

export const FREQUENCY_UNIT: Record<GoalFrequency, string> = {
  weekly: "sett.",
  monthly: "mese",
};

/** Daily effect of an accrual on the Safe-to-Spend: the amount spread over the days of its period. */
export function dailyImpact(amount: number, frequency: GoalFrequency): number {
  return (amount * (frequency === "monthly" ? 12 : 52)) / 365;
}

/** Remaining accruals, e.g. "7 mesi" or "3 sett.". */
export function periodsLeft(goal: Goal): string | null {
  const remaining = Number(goal.remaining_amount);
  const installment = Number(goal.installment_amount);
  if (remaining <= 0 || installment <= 0) return null;
  const count = Math.ceil(remaining / installment);
  if (goal.installment_frequency === "weekly") return `${count} sett.`;
  return `${count} ${count === 1 ? "mese" : "mesi"}`;
}

/** Days between the estimated completion and the deadline: positive means ahead of schedule. */
export function daysAhead(goal: Goal): number | null {
  if (!goal.estimated_completion_date) return null;
  return dayNumber(goal.deadline) - dayNumber(goal.estimated_completion_date);
}

export type GoalBadge = { label: string; tone: Tone | "neutral" };

export function planBadge(goal: Goal): GoalBadge {
  if (goal.status === "completed") return { label: "Completato", tone: "success" };
  if (goal.status === "suspended") return { label: "Sospeso", tone: "neutral" };
  if (goal.status === "expired" || goal.is_overdue) return { label: "Scaduto", tone: "danger" };
  const ahead = daysAhead(goal);
  if (ahead === null) return { label: "Attivo", tone: "neutral" };
  return ahead >= 0
    ? { label: "In linea con il piano", tone: "success" }
    : { label: "In ritardo sul piano", tone: "primary" };
}