import type { IconName } from "@/components/ui/Icon";
import type { Achievement } from "@/services/achievement-service";

export interface Unit {
  one: string;
  many: string;
}

/** The API sends plain counters: the unit (days or weeks) is read from the rule description. */
export function unitOf(achievement: Achievement): Unit | null {
  const text = achievement.description.toLowerCase();
  if (text.includes("settiman")) return { one: "settimana", many: "settimane" };
  if (text.includes("giorn")) return { one: "giorno", many: "giorni" };
  return null;
}

export function formatCount(value: number, unit: Unit | null): string {
  if (!unit) return String(value);
  return `${value} ${value === 1 ? unit.one : unit.many}`;
}

export function percent(achievement: Achievement): number {
  return Math.round(
    (achievement.progress_current / achievement.progress_target) * 100,
  );
}

export function iconFor(achievement: Achievement): IconName {
  const name = achievement.name.toLowerCase();
  if (name.includes("buffer")) return "shieldCheck";
  if (name.includes("saldo") || name.includes("riconcil")) return "ledger";
  return "trophy";
}
